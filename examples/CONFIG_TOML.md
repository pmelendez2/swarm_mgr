<!-- SPDX-License-Identifier: MIT -->

# TOML configuration reference

**Purpose:** Explain each configuration section and the complete synthetic example.

**Intended audience:** Linux users and administrators.


## Configuration file

Default: `~/.config/swarm_mgr/swarm.toml`. Override using `-c` or
`SWARM_MGR_CONFIG`. Edit the installed example before live use.

## Complete example

```toml
# Synthetic example. Replace paths and hostnames before live deployment.
stack_order = ["web", "worker"]

[secrets]
age_file = "/opt/example/config/environment.age"
identity_dir = "/opt/example/identities"
identity_suffix = ".agekey"

[secrets.identity_names]
manager = "example-manager"

[stacks.web]
host = "worker.example.com"
compose = "/opt/example/web/compose.yml"
post_deploy = ["notify"]

[stacks.web.env]
TZ = "UTC"

[stacks.worker]
host = "worker.example.com"
compose = "/opt/example/worker/compose.yml"
secrets = ["WORKER_PASSWORD"]
secret_file = "/opt/example/config/worker.age"

[stacks.worker.env]
TZ = "UTC"

[hooks.notify]
host = "manager.example.com"
command = "/opt/example/scripts/notify.sh"
ssh_auth_sock = "/opt/example/agent.sock"
```

## Deployment order

`stack_order` is an optional top-level array. If absent or empty, names are
sorted alphabetically. A nonempty array must list every stack exactly once.
Removal reverses that order. The name `all` is reserved.

## Secrets

| Field | Meaning |
| --- | --- |
| `age_file` | Default encrypted variable file. |
| `identity_dir` | Directory containing AGE identities. |
| `identity_suffix` | Suffix appended to the resolved hostname. |
| `identity_names` | Optional hostname-to-identity-base mapping. |

The section is required only when a stack declares encrypted variables.
The local hostname comes from `/etc/hostname`. CLI identity overrides take
precedence. AGE file precedence is CLI override, stack `secret_file`, global
`age_file`. Decrypted lines use `KEY=VALUE`, optionally prefixed by `export`.
Blank and comment lines are ignored; no shell evaluation occurs. Matching
outer quotes are removed. Only requested variables enter the deployment
process environment; required secrets override same-named non-secret values.
Do not put secret values in TOML or hook commands.

## Stacks

| Field | Requirement |
| --- | --- |
| `host` | Required descriptive host, not a Docker endpoint selector. |
| `compose` | Required local Compose file path. |
| `env` | Optional string-to-string non-secret variables. |
| `secrets` | Optional list of required encrypted variable names. |
| `secret_file` | Optional stack-specific AGE file. |
| `post_deploy` | Optional ordered list of named hooks. |

Use Compose placement constraints to select Swarm nodes. The configured
Docker CLI context controls the actual endpoint. Keep CLI-control variables
(such as DOCKER_HOST, DOCKER_CONTEXT and PATH) out of stack environment
settings; they can change the Docker command or endpoint used for deployment.

## Hooks

The `hooks` table may be empty. Each hook has a required `host` and `command`,
and optional `ssh_auth_sock` on the remote host. Commands run via SSH after
a successful deployment command, not after a health check. Use only trusted
administrator-defined commands. Hook failure stops the bulk operation.

## Validate

```bash
swarm_mgr -c examples/swarm_mgr.example.toml --validate-config
```

Schema validation is offline. It does not validate real paths, credentials,
network reachability or the contents of Compose files.
