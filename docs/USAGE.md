<!-- SPDX-License-Identifier: MIT -->

# Command reference

**Purpose:** Describe CLI commands, options and operation results.

**Intended audience:** Linux users and administrators.


## Commands

| Command | Behavior |
| --- | --- |
| `swarm_mgr` | Help and configured stack names. |
| `swarm_mgr -h` or `swarm_mgr --help` | Help; remains available without valid configuration. |
| `swarm_mgr -V` or `swarm_mgr --version` | Application version. |
| `swarm_mgr -l` or `swarm_mgr --list` | Live Swarm inventory. |
| `swarm_mgr -d NAME` or `swarm_mgr --deploy NAME` | Replace a named configured stack. |
| `swarm_mgr -d all` | Deploy in configured order. |
| `swarm_mgr -r NAME` or `swarm_mgr --remove NAME` | Remove a named configured stack. |
| `swarm_mgr -r all` | Remove in reverse deployment order. |
| `swarm_mgr --validate-config` | Validate configuration offline. |

## Options

| Option | Meaning |
| --- | --- |
| `-c` / `--config` | Alternate TOML file; overrides `SWARM_MGR_CONFIG`. |
| `--secrets-file` | Override AGE file for deployment. |
| `--identity-file` | Override AGE identity for deployment. |
| `--dry-run` | Preview deployment or removal without external commands. |

Actions are mutually exclusive. Dry-run cannot be combined with inventory.
The default configuration is `~/.config/swarm_mgr/swarm.toml`.

## Examples

```bash
swarm_mgr -c examples/swarm_mgr.example.toml --validate-config
swarm_mgr -c examples/swarm_mgr.example.toml --help
swarm_mgr -c examples/swarm_mgr.example.toml -d all --dry-run
swarm_mgr -c examples/swarm_mgr.example.toml -r all --dry-run
```

## Operation results

Deployment validates all selected Compose paths and required secrets before
removal. It removes each stack, waits up to 30 seconds for stack and network
removal, deploys with `--detach=true`, then runs post-deploy SSH hooks.
Success of the deploy command is not proof that services are healthy.
Standalone removal requests deletion without waiting for convergence.
Bulk operations stop on the first failure and report succeeded, failed and
not-attempted counts. A failure returns nonzero; earlier changes remain.
Dry-run prints environment names rather than values and hook names/hosts
rather than command text. It does not validate live prerequisites.

See [configuration](../examples/CONFIG_TOML.md).
