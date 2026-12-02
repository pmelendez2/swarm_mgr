use serde::Deserialize;
use std::collections::HashMap;
use std::fs;
use std::path::Path;

#[derive(Debug, Deserialize)]
pub struct Config {
    // Explic deployment order for managed stacks.
    // "all" uses this order
    // "stop" will use the reverse order
    #[serde(default)]
    pub stack_order: Vec<String>,

    pub stacks: HashMap<String, StackConfig>,
    pub hooks: HashMap<String, HookConfig>,

    #[serde(default)]
    pub secrets: Option<SecretsConfig>,
}

#[derive(Debug, Deserialize)]
pub struct SecretsConfig {
    pub age_file: String,
    pub identity_dir: String,
    pub identity_suffix: String,

    #[serde(default)]
    pub identity_names: HashMap<String, String>,
}

#[derive(Debug, Deserialize)]
pub struct StackConfig {
    pub host: String,
    pub compose: String,

    #[serde(default)]
    pub env: HashMap<String, String>,

    #[serde(default)]
    pub secrets: Vec<String>,

    #[serde(default)]
    pub post_deploy: Vec<String>,

    /// Optional per-stack AGE secrets file.
    #[serde(default)]
    pub secret_file: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct HookConfig {
    pub host: String,
    pub command: String,

    #[serde(default)]
    pub ssh_auth_sock: Option<String>,
}

impl Config {
    pub fn get_stack(&self, name: &str) -> Option<&StackConfig> {
        self.stacks.get(name)
    }

    pub fn get_hook(&self, name: &str) -> Option<&HookConfig> {
        self.hooks.get(name)
    }

    // Return stack names in the configured deployment order
    //
    // if stack is omitted, fall back to alphabetic order.
    // Also validate that:
    // 1. every name in stack_order exists in [stacks]
    // 2. every configured stack appears in stack_order

    pub fn ordered_stack_names(&self) -> Result<Vec<String>, Box<dyn std::error::Error>> {
        // Backward compatibile fallback when stack_order
        // is not configured
        if self.stack_order.is_empty() {
            let mut names: Vec<String> = self.stacks.keys().cloned().collect();

            names.sort();

            return Ok(names);
        }

        // Detect names in stack_order that do not
        // correspond to a configred stack.
        for name in &self.stack_order {
            if !self.stacks.contains_key(name) {
                return Err(format!(
                    "stack_order contains \
                        unknown stack: {name}"
                )
                .into());
            }
        }

        // Ensure every managed stack is represented
        // in stack_order
        for name in self.stacks.keys() {
            if !self.stack_order.contains(name) {
                return Err(format!(
                    "stack '{name}' is missing \
                        from stack_order"
                )
                .into());
            }
        }

        // Returned a copy because callers may modify
        // the order, such as reversing it for stop
        Ok(self.stack_order.clone())
    }
}

pub fn load_config<P>(path: P) -> Result<Config, Box<dyn std::error::Error>>
where
    P: AsRef<Path>,
{
    let contents = fs::read_to_string(path)?;

    let config: Config = toml::from_str(&contents)?;

    Ok(config)
}
