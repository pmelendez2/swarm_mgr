<!-- SPDX-License-Identifier: MIT -->

# swarm_mgr — Docker Swarm Stack Manager

**Purpose:** Introduce the application, its capabilities and installation.

**Intended audience:** Linux users and administrators.


`swarm_mgr` is a Rust-based command-line application for managing configured
Docker Swarm stacks. It centralizes deployment order, Compose paths,
non-secret environment variables, AGE-encrypted variables and optional
post-deployment SSH hooks. It invokes the Docker CLI on the selected Docker
endpoint; it does not create a Swarm or replace Docker Engine.

## Installation

Download the matching Linux AMD64 or ARM64 package and checksum from
[GitHub releases](https://github.com/pmelendez2/swarm_mgr/releases).
Follow the [installation guide](docs/INSTALLATION.md) and the
[configuration guide](examples/CONFIG_TOML.md).

## Features

| Capability | Behavior |
| --- | --- |
| Discovery | Help lists configured stack names alphabetically. |
| Inventory | List live Swarm nodes, services and stacks. |
| Deployment | Replace a stack, wait for its resources to disappear, then deploy. |
| Ordering | Explicit deployment order; reverse order for removal. |
| Secrets | Global and per-stack AGE files with CLI overrides. |
| Hooks | Optional SSH commands after successful stack deployment. |
| Dry-run | Preview without invoking Docker, AGE or SSH. |
| Validation | Validate TOML and cross-references offline. |

## Get started

```bash
swarm_mgr --help
swarm_mgr --version
swarm_mgr --validate-config
swarm_mgr -d all --dry-run
swarm_mgr -r all --dry-run
```

## Project scope and limitations

Deployment is replacement, not a rolling update. It removes the existing
stack before redeployment and can interrupt workloads. Bulk operations stop
on the first failure; completed changes are not rolled back. Hooks execute
trusted administrator-defined commands. The stack `host` field is descriptive
and does not select a remote Docker endpoint or a placement constraint.
The Docker CLI must already address a Swarm manager for live operations.

## Software versions

Development target: <!-- current-version:swarm_mgr -->0.1.0<!-- /current-version:swarm_mgr -->

See [VERSION.md](VERSION.md) and the [initial release notes](docs/releases/0.1.0.md).

## Documentation and development

- [Command reference](docs/USAGE.md)
- [Development and verification](docs/DEVELOPMENT.md)
- [AI usage](AIUSAGE.md)
- [Code of Conduct](CODE_OF_CONDUCT.md)

## License

MIT. See [LICENSE](LICENSE). Third-party notices are generated from the
locked dependency sources and included in release packages.
