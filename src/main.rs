use clap::{ArgGroup, Parser};
use std::path::PathBuf;

mod config;
mod docker;
mod hooks;
mod secrets;

#[derive(Parser)]
#[command(name = "swarm_mgr")]
#[command(about = "Manage Docker Swarm stacks in the Home Lab")]
#[command(group(
    ArgGroup::new("action")
        .required(true)
        .args(["deploy", "remove", "list"])
))]
struct Cli {
    /// Configuration file path
    #[arg(short = 'c', long = "config", env = "SWARM_MGR_CONFIG")]
    config: Option<PathBuf>,

    // Deploy is a top-level option
    /// Deploy one managed stack, or all managed stacks
    #[arg(short = 'd', long = "deploy", value_name = "STACK|all")]
    deploy: Option<String>,

    // Remove also accepts a stack or "all"
    /// Remove one managed stack or all managed stacks
    #[arg(short = 'r', long = "remove", value_name = "STACK|all")]
    remove: Option<String>,

    // List is a top-level flag
    /// List swarm nodes, services, and stacks
    #[arg(short = 'l', long = "list")]
    list: bool,

    /// Override AGE encrypted secrets file
    #[arg(long = "secrets-file")]
    secrets_file: Option<PathBuf>,

    /// Override AGE identity file
    #[arg(long = "identity-file")]
    identity_file: Option<PathBuf>,

    /// Show actions without changing the Swarm
    #[arg(long = "dry-run")]
    dry_run: bool,
}

fn default_config_path() -> PathBuf {
    let home = std::env::var_os("HOME")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("."));

    home.join(".config").join("swarm_mgr").join("swarm.toml")
}

// helper that contains the deployment logic for one stack.
//
// Commands::Deploy and Commands::All both call this function,
// so they use the same:
//   - env handling
//   - AGE secret handling
//   - dry-run behavior
//   - post-deploy hooks
fn deploy_managed_stack(
    cli: &Cli,
    config: &config::Config,
    stack: &str,
) -> Result<(), Box<dyn std::error::Error>> {
    let stack_config = config
        .get_stack(stack)
        .ok_or_else(|| format!("unknown stack: {stack}"))?;

    let mut deploy_env = stack_config.env.clone();

    if !stack_config.secrets.is_empty() {
        let secrets_config = config.secrets.as_ref().ok_or(
            "stack requires secrets, but \
                [secrets] is not configured",
        )?;

        // CHANGE: Allow a stack-specific AGE secrets file while preserving
        // the command-line override and global default.
        let secrets_file = cli
            .secrets_file
            .clone()
            .or_else(|| stack_config.secret_file.as_ref().map(PathBuf::from))
            .unwrap_or_else(|| PathBuf::from(&secrets_config.age_file));

        let identity_file = match cli.identity_file.clone() {
            Some(path) => path,

            None => secrets::resolve_identity_file(secrets_config)?,
        };

        let decrypted = secrets::load_age_secrets(&secrets_file, &identity_file)?;

        for secret_name in &stack_config.secrets {
            let value = decrypted.get(secret_name).ok_or_else(|| {
                format!(
                    "required secret not found: \
                        {secret_name}"
                )
            })?;

            deploy_env.insert(secret_name.clone(), value.clone());
        }
    }

    println!("Deploy stack: {stack}");

    println!("  host: {}", stack_config.host);

    println!("  compose: {}", stack_config.compose);

    if cli.dry_run {
        docker::show_deploy_command(stack, &stack_config.compose, &deploy_env)?;

        hooks::show_post_deploy_hooks(config, &stack_config.post_deploy)?;
    } else {
        docker::deploy_stack(stack, &stack_config.compose, &deploy_env)?;

        hooks::run_post_deploy_hooks(config, &stack_config.post_deploy)?;
    }

    Ok(())
}

// New helper for removing one configured stack.
//
// Commands::Remove and Commands::Stop both use this function
fn remove_managed_stack(
    cli: &Cli,
    config: &config::Config,
    stack: &str,
) -> Result<(), Box<dyn std::error::Error>> {
    if config.get_stack(stack).is_none() {
        return Err(format!("unknown stack: {stack}").into());
    }

    println!("Remove stack: {stack}");

    if cli.dry_run {
        docker::show_remove_command(stack);
    } else {
        docker::remove_stack(stack)?;
    }

    Ok(())
}

// Implements --deploy all
fn deploy_all_stacks(cli: &Cli, config: &config::Config) -> Result<(), Box<dyn std::error::Error>> {
    let stacks = config.ordered_stack_names()?;

    for stack in stacks {
        deploy_managed_stack(cli, config, &stack)?;
    }

    Ok(())
}

// Implements --remove all
// Currently Remove and Stop map to docker stack rm,
// so they share the same revers-order behavior
fn remove_all_stacks(cli: &Cli, config: &config::Config) -> Result<(), Box<dyn std::error::Error>> {
    let mut stacks = config.ordered_stack_names()?;

    stacks.reverse();

    for stack in stacks {
        remove_managed_stack(cli, config, &stack)?;
    }

    Ok(())
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let cli = Cli::parse();

    let config_path = cli.config.clone().unwrap_or_else(default_config_path);

    let config = config::load_config(&config_path).map_err(|error| {
        format!(
            "Could not load config {}: \
                    {error}",
            config_path.display()
        )
    })?;

    // Propagate manager-validation erros diretly.
    docker::validate_swarm_manager()?;

    // Top-level option processing
    if cli.list {
        docker::list_swarm()?;
        return Ok(());
    }

    if let Some(stack) = &cli.deploy {
        if stack == "all" {
            deploy_all_stacks(&cli, &config)?;
        } else {
            deploy_managed_stack(&cli, &config, stack)?;
        }

        return Ok(());
    }

    if let Some(stack) = &cli.remove {
        if stack == "all" {
            remove_all_stacks(&cli, &config)?;
        } else {
            remove_managed_stack(&cli, &config, stack)?;
        }

        return Ok(());
    }

    Ok(())
}
