use std::collections::HashMap;
use std::path::Path;
use std::process::Command;
use std::thread;
use std::time::Duration;

const STACK_REMOVE_TIMEOUT_SECS: u64 = 30;
const STACK_REMOVE_POLL_MILLIS: u64 = 500;

pub fn remove_stack(stack: &str) -> Result<(), Box<dyn std::error::Error>> {
    println!("Removing stack: {stack}");

    run_docker(&["stack", "rm", stack])?;

    Ok(())
}

fn wait_for_stack_removed(
    stack: &str,
) -> Result<(), Box<dyn std::error::Error>> {
    let timeout = Duration::from_secs(STACK_REMOVE_TIMEOUT_SECS);
    let poll = Duration::from_millis(STACK_REMOVE_POLL_MILLIS);
    let started = std::time::Instant::now();

    loop {
        // CHANGE: Docker may remove the stack from `docker stack ls`
        // before all stack-scoped networks have been deleted. Wait for
        // both the stack and its networks to disappear before redeploying.
        let stack_output = Command::new("docker")
            .args(["stack", "ls", "--format", "{{.Name}}"])
            .output()?;

        if !stack_output.status.success() {
            return Err("docker stack ls failed".into());
        }

        let stacks = String::from_utf8(stack_output.stdout)?;
        let stack_exists = stacks.lines().any(|name| name == stack);

        let network_filter =
            format!("label=com.docker.stack.namespace={stack}");

        let network_output = Command::new("docker")
            .args([
                "network",
                "ls",
                "--filter",
                &network_filter,
                "--format",
                "{{.Name}}",
            ])
            .output()?;

        if !network_output.status.success() {
            return Err("docker network ls failed".into());
        }

        let networks = String::from_utf8(network_output.stdout)?;
        let network_exists = networks.lines().any(|name| !name.is_empty());

        if !stack_exists && !network_exists {
            return Ok(());
        }

        if started.elapsed() >= timeout {
            return Err(format!(
                "timed out waiting for stack '{stack}' resources to be removed"
            )
            .into());
        }

        thread::sleep(poll);
    }
}

// Helper used by --dry-run for remove.
// It displays the Docker command without executing it.
pub fn show_remove_command(stack: &str) {
    println!("docker stack rm {stack}");
}

pub fn deploy_stack(
    stack: &str,
    compose: &str,
    env: &HashMap<String, String>,
) -> Result<(), Box<dyn std::error::Error>> {
    validate_compose_file(compose)?;

    println!("Using {compose}");

    remove_stack(stack)?;

    wait_for_stack_removed(stack)?;

    run_docker_with_env(
        &["stack", "deploy", "-c", compose, stack, "--detach=true"],
        env,
    )?;

    Ok(())
}

pub fn validate_swarm_manager() -> Result<(), Box<dyn std::error::Error>> {
    let output = Command::new("docker")
        .args(["info", "--format", "{{.Swarm.ControlAvailable}}"])
        .output()?;

    if !output.status.success() {
        return Err("docker info failed".into());
    }

    let control_available = String::from_utf8(output.stdout)?;

    if control_available.trim() != "true" {
        return Err("this node is not a Swarm manager".into());
    }

    Ok(())
}

fn run_docker(args: &[&str]) -> Result<(), Box<dyn std::error::Error>> {
    let status = Command::new("docker").args(args).status()?;

    if !status.success() {
        return Err(format!("docker {} failed", args.join(" ")).into());
    }

    Ok(())
}

fn run_docker_with_env(
    args: &[&str],
    env: &HashMap<String, String>,
) -> Result<(), Box<dyn std::error::Error>> {
    let status = Command::new("docker").args(args).envs(env).status()?;

    if !status.success() {
        return Err(format!("docker {} failed", args.join(" ")).into());
    }
    Ok(())
}

pub fn list_swarm() -> Result<(), Box<dyn std::error::Error>> {
    println!("Nodes:");
    run_docker(&["node", "ls"])?;

    println!();
    println!("Services:");
    run_docker(&["service", "ls"])?;

    println!();
    println!("Stacks:");
    run_docker(&["stack", "ls"])?;

    Ok(())
}
pub fn validate_compose_file(
    compose: &str,
) -> Result<(), Box<dyn std::error::Error>> {
    let path = Path::new(compose);

    if !path.is_file() {
        return Err(format!("compose file not found: {compose}").into());
    }

    Ok(())
}

pub fn show_deploy_command(
    stack: &str,
    compose: &str,
    env: &HashMap<String, String>,
) -> Result<(), Box<dyn std::error::Error>> {
    if !env.is_empty() {
        println!("Environment:");

        let mut names: Vec<_> = env.keys().collect();

        names.sort();

        for name in names {
            println!("  {name}");
        }
    }

    println!("docker stack rm {stack}");
    println!(
        "wait for stack and network removal \
        (timeout {}s)",
        STACK_REMOVE_TIMEOUT_SECS
    );

    println!(
        "docker stack deploy \
        -c {compose} \
        {stack} \
        --detach=true"
    );

    Ok(())
}
