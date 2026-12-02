use crate::config::SecretsConfig;
use std::collections::HashMap;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

pub fn local_hostname() -> Result<String, Box<dyn std::error::Error>> {
    let hostname = fs::read_to_string("/etc/hostname")?;

    let hostname = hostname.trim();

    if hostname.is_empty() {
        return Err("local hostname is empty".into());
    }

    Ok(hostname.to_string())
}

pub fn resolve_identity_file(
    config: &SecretsConfig,
) -> Result<PathBuf, Box<dyn std::error::Error>> {
    let hostname = local_hostname()?;

    let identity_name = config
        .identity_names
        .get(&hostname)
        .map(String::as_str)
        .unwrap_or(&hostname);

    let filename = format!("{}{}", identity_name, config.identity_suffix);

    Ok(Path::new(&config.identity_dir).join(filename))
}

pub fn load_age_secrets(
    secrets_file: &Path,
    identity_file: &Path,
) -> Result<HashMap<String, String>, Box<dyn std::error::Error>> {
    if !secrets_file.is_file() {
        return Err(format!(
            "AGE secrets file not found: {}",
            secrets_file.display()
        )
        .into());
    }

    if !identity_file.is_file() {
        return Err(format!(
            "AGE identity file not found: {}",
            identity_file.display()
        )
        .into());
    }

    let output = Command::new("age")
        .arg("--decrypt")
        .arg("-i")
        .arg(identity_file)
        .arg(secrets_file)
        .output()?;

    if !output.status.success() {
        return Err("AGE decryption failed".into());
    }

    let plaintext = String::from_utf8(output.stdout)?;

    Ok(parse_secrets(&plaintext))
}

fn parse_secrets(plaintext: &str) -> HashMap<String, String> {
    let mut secrets = HashMap::new();

    for line in plaintext.lines() {
        let line = line.trim();

        if line.is_empty() || line.starts_with('#') {
            continue;
        }

        let line = line.strip_prefix("export ").unwrap_or(line).trim();

        let Some((name, value)) = line.split_once('=') else {
            continue;
        };

        let name = name.trim();
        let value = value.trim();
        if name.is_empty() {
            continue;
        }
        let value = if value.len() >= 2
            && ((value.starts_with('"') && value.ends_with('"'))
                || (value.starts_with('\'') && value.ends_with('\'')))
        {
            &value[1..value.len() - 1]
        } else {
            value
        };
        secrets.insert(name.to_string(), value.to_string());
    }

    secrets
}

#[cfg(test)]
#[path = "../tests/unit/secrets.rs"]
mod tests;
