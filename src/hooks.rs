use crate::config::Config;
use std::process::Command;

fn run_ssh(host: &str, remote_command: &str) -> Result<(), Box<dyn std::error::Error>> {
    let status = Command::new("ssh").arg(host).arg(remote_command).status()?;

    if !status.success() {
        return Err(format!("SSH command failed on {host}").into());
    }

    Ok(())
}

fn run_hook(
    host: &str,
    command: &str,
    ssh_auth_sock: Option<&str>,
) -> Result<(), Box<dyn std::error::Error>> {
    let remote_command = match ssh_auth_sock {
        Some(sock) => {
            format!("SSH_AUTH_SOCK={} {}", sock, command,)
        }

        None => command.to_string(),
    };

    run_ssh(host, &remote_command)
}

pub fn run_post_deploy_hooks(
    config: &Config,
    hook_names: &[String],
) -> Result<(), Box<dyn std::error::Error>> {
    for hook_name in hook_names {
        let hook = config
            .get_hook(hook_name)
            .ok_or_else(|| format!("unknown hook: {hook_name}"))?;

        println!(
            "Running post-deploy hook: \
            {hook_name}"
        );

        run_hook(&hook.host, &hook.command, hook.ssh_auth_sock.as_deref())?;
    }

    Ok(())
}

pub fn show_post_deploy_hooks(
    config: &Config,
    hook_names: &[String],
) -> Result<(), Box<dyn std::error::Error>> {
    for hook_name in hook_names {
        let hook = config
            .get_hook(hook_name)
            .ok_or_else(|| format!("unknown hook: {hook_name}"))?;

        let remote_command = match hook.ssh_auth_sock.as_deref() {
            Some(sock) => {
                format!("SSH_AUTH_SOCK={} {}", sock, hook.command,)
            }

            None => hook.command.clone(),
        };

        println!("Post-deploy hook: {hook_name}");

        println!("  ssh {} '{}'", hook.host, remote_command,);
    }

    Ok(())
}
