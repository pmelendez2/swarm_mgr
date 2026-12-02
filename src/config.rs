use serde::Deserialize;
use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::Path;

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Config {
    // Explic deployment order for managed stacks.
    // "all" uses this order
    // "stop" will use the reverse order
    #[serde(default)]
    pub stack_order: Vec<String>,

    pub stacks: HashMap<String, StackConfig>,
    #[serde(default)]
    pub hooks: HashMap<String, HookConfig>,

    #[serde(default)]
    pub secrets: Option<SecretsConfig>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SecretsConfig {
    pub age_file: String,
    pub identity_dir: String,
    pub identity_suffix: String,

    #[serde(default)]
    pub identity_names: HashMap<String, String>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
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
#[serde(deny_unknown_fields)]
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

    pub fn ordered_stack_names(
        &self,
    ) -> Result<Vec<String>, Box<dyn std::error::Error>> {
        // Backward compatibile fallback when stack_order
        // is not configured
        if self.stack_order.is_empty() {
            let mut names: Vec<String> = self.stacks.keys().cloned().collect();

            names.sort();

            return Ok(names);
        }

        // Detect names in stack_order that do not
        // correspond to a configred stack.
        let mut seen = HashSet::new();
        for name in &self.stack_order {
            if !seen.insert(name) {
                return Err(
                    format!("duplicate stack in stack_order: {name}").into()
                );
            }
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

    let config: Config = toml::from_str(&contents)
        .map_err(|_| "invalid configuration schema or TOML syntax")?;
    config.validate()?;

    Ok(config)
}

fn valid_name(name: &str) -> bool {
    !name.is_empty()
        && name.as_bytes()[0].is_ascii_alphanumeric()
        && name.bytes().all(|b| {
            b.is_ascii_alphanumeric() || b == b'_' || b == b'-' || b == b'.'
        })
}

fn valid_key(name: &str) -> bool {
    !name.is_empty() && !name.contains('=') && !name.contains('\0')
}

impl Config {
    fn validate(&self) -> Result<(), Box<dyn std::error::Error>> {
        self.ordered_stack_names()?;
        for (name, stack) in &self.stacks {
            if name == "all" || !valid_name(name) {
                return Err("invalid or reserved stack name".into());
            }
            if stack.host.trim().is_empty() || stack.compose.trim().is_empty() {
                return Err("stack host and compose must not be empty".into());
            }
            if stack
                .env
                .iter()
                .any(|(key, value)| !valid_key(key) || value.contains('\0'))
                || stack.secrets.iter().any(|key| !valid_key(key))
            {
                return Err("invalid environment variable".into());
            }
            if !stack.secrets.is_empty() && self.secrets.is_none() {
                return Err("stack requires [secrets]".into());
            }
            if stack.secret_file.as_ref().is_some_and(|p| p.trim().is_empty()) {
                return Err("secret_file must not be empty".into());
            }
            for hook in &stack.post_deploy {
                if !self.hooks.contains_key(hook) {
                    return Err(format!("unknown hook: {hook}").into());
                }
            }
        }
        for hook in self.hooks.values() {
            if hook.host.is_empty()
                || hook.host.starts_with('-')
                || hook.host.chars().any(char::is_whitespace)
                || hook.command.trim().is_empty()
                || hook.ssh_auth_sock.as_ref().is_some_and(|s| s.is_empty())
            {
                return Err("invalid hook configuration".into());
            }
        }
        if let Some(settings) = &self.secrets
            && (settings.age_file.trim().is_empty()
                || settings.identity_dir.trim().is_empty()
                || settings.identity_suffix.is_empty()
                || settings.identity_names.iter().any(|(key, value)| {
                    key.is_empty() || value.is_empty() || value.contains('/')
                }))
        {
            return Err("invalid secrets configuration".into());
        }
        Ok(())
    }
}

#[cfg(test)]
#[path = "../tests/unit/config.rs"]
mod tests;
