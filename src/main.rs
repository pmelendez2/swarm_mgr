use clap::{ArgGroup, CommandFactory, Parser};
use std::collections::HashMap;
use std::path::PathBuf;

mod config;
mod docker;
mod hooks;
mod secrets;

#[derive(Parser)]
#[command(name = "swarm_mgr", version, disable_help_flag = true)]
#[command(about = "Manage Docker Swarm stacks")]
#[command(group(ArgGroup::new("action").args([
    "deploy", "remove", "list", "validate_config", "help"
])))]
struct Cli {
    /// Configuration file (default: ~/.config/swarm_mgr/swarm.toml)
    #[arg(short, long, env = "SWARM_MGR_CONFIG")]
    config: Option<PathBuf>,
    /// Deploy a configured stack or all
    #[arg(short, long, value_name = "STACK")]
    deploy: Option<String>,
    /// Remove a configured stack or all
    #[arg(short, long, value_name = "STACK")]
    remove: Option<String>,
    /// List Swarm nodes, services and stacks
    #[arg(short, long, conflicts_with = "dry_run")]
    list: bool,
    /// Override AGE encrypted secrets file
    #[arg(long, requires = "deploy")]
    secrets_file: Option<PathBuf>,
    /// Override AGE identity file
    #[arg(long, requires = "deploy")]
    identity_file: Option<PathBuf>,
    /// Preview deploy or remove without external commands
    #[arg(long, conflicts_with_all = ["list", "validate_config", "help"])]
    dry_run: bool,
    /// Validate configuration without external commands
    #[arg(long)]
    validate_config: bool,
    /// Print help and configured stack names
    #[arg(short = 'h', long)]
    help: bool,
}

type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

fn default_config_path() -> PathBuf {
    std::env::var_os("HOME")
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("."))
        .join(".config/swarm_mgr/swarm.toml")
}

fn names(config: &config::Config) -> Vec<String> {
    let mut names: Vec<_> = config.stacks.keys().cloned().collect();
    names.sort();
    names
}

fn select(config: &config::Config, selector: &str) -> Result<Vec<String>> {
    if selector == "all" {
        return config.ordered_stack_names();
    }
    if config.get_stack(selector).is_none() {
        return Err(format!(
            "unknown stack: {selector}; configured stacks: {}",
            names(config).join(", ")
        )
        .into());
    }
    Ok(vec![selector.to_string()])
}

fn deployment_env(
    cli: &Cli,
    config: &config::Config,
    stack: &config::StackConfig,
) -> Result<HashMap<String, String>> {
    let mut env = stack.env.clone();
    if stack.secrets.is_empty() {
        return Ok(env);
    }
    let settings = config.secrets.as_ref().ok_or("missing [secrets]")?;
    let file = cli
        .secrets_file
        .clone()
        .or_else(|| stack.secret_file.as_ref().map(PathBuf::from))
        .unwrap_or_else(|| PathBuf::from(&settings.age_file));
    let identity = match &cli.identity_file {
        Some(path) => path.clone(),
        None => secrets::resolve_identity_file(settings)?,
    };
    let decrypted = secrets::load_age_secrets(&file, &identity)?;
    for name in &stack.secrets {
        let value = decrypted
            .get(name)
            .ok_or_else(|| format!("required secret not found: {name}"))?;
        if value.contains('\0') {
            return Err(
                format!("required secret contains a NUL: {name}").into()
            );
        }
        env.insert(name.clone(), value.clone());
    }
    Ok(env)
}

fn operate(cli: &Cli, config: &config::Config) -> Result<()> {
    let (deploy, selector) = match (&cli.deploy, &cli.remove) {
        (Some(name), None) => (true, name),
        (None, Some(name)) => (false, name),
        _ => return Err("select deploy or remove".into()),
    };
    let mut selected = select(config, selector)?;
    if !deploy {
        selected.reverse();
    }
    // Resolve all selected deployment prerequisites before any removal.
    let mut prepared = HashMap::new();
    if deploy && !cli.dry_run {
        for name in &selected {
            let stack = &config.stacks[name];
            docker::validate_compose_file(&stack.compose)?;
            prepared.insert(name.clone(), deployment_env(cli, config, stack)?);
        }
    }
    if !cli.dry_run {
        docker::validate_swarm_manager()?;
    }
    let total = selected.len();
    for (index, name) in selected.iter().enumerate() {
        let stack = &config.stacks[name];
        println!("Stack: {name} (host metadata: {})", stack.host);
        let result = if deploy {
            if cli.dry_run {
                let mut env = stack.env.clone();
                for key in &stack.secrets {
                    env.insert(key.clone(), String::new());
                }
                docker::show_deploy_command(name, &stack.compose, &env)
                    .and_then(|()| {
                        hooks::show_post_deploy_hooks(
                            config,
                            &stack.post_deploy,
                        )
                    })
            } else {
                docker::deploy_stack(name, &stack.compose, &prepared[name])
                    .and_then(|()| {
                        hooks::run_post_deploy_hooks(config, &stack.post_deploy)
                    })
            }
        } else if cli.dry_run {
            docker::show_remove_command(name);
            Ok(())
        } else {
            docker::remove_stack(name)
        };
        if let Err(error) = result {
            eprintln!("FAILED: {name}: {error}");
            eprintln!(
                "Stacks: {index} succeeded, 1 failed, {} not attempted",
                total - index - 1
            );
            return Err("operation stopped after failure".into());
        }
        println!("OK: {name}");
    }
    println!("Stacks: {total} succeeded, 0 failed, 0 not attempted");
    Ok(())
}

fn run() -> Result<()> {
    let cli = Cli::parse();
    let path = cli.config.clone().unwrap_or_else(default_config_path);
    if cli.help
        || (cli.deploy.is_none()
            && cli.remove.is_none()
            && !cli.list
            && !cli.validate_config
            && !cli.dry_run)
    {
        Cli::command().print_help()?;
        println!();
        match config::load_config(&path) {
            Ok(config) => {
                println!("Configured stacks:");
                for name in names(&config) {
                    println!("  {name}");
                }
            }
            Err(_) => {
                println!("Configured stacks unavailable; check configuration.")
            }
        }
        return Ok(());
    }
    if cli.list {
        docker::validate_swarm_manager()?;
        return docker::list_swarm();
    }
    let config = config::load_config(&path)?;
    if cli.validate_config {
        println!("Configuration valid");
        return Ok(());
    }
    operate(&cli, &config)
}

fn main() -> std::process::ExitCode {
    match run() {
        Ok(()) => std::process::ExitCode::SUCCESS,
        Err(error) => {
            eprintln!("ERROR: {error}");
            std::process::ExitCode::FAILURE
        }
    }
}
