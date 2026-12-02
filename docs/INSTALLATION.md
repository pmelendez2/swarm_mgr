<!-- SPDX-License-Identifier: MIT -->

# Install on Linux

**Purpose:** Install a verified release and prepare configuration before operating Swarm stacks.

**Intended audience:** Linux users and administrators.

Development target: <!-- current-version:swarm_mgr -->0.1.0<!-- /current-version:swarm_mgr -->

## 1. Prerequisites

Use compatible 64-bit GNU/Linux, Docker CLI and access to a Swarm manager,
Bash, curl, tar, sha256sum and install. AGE is needed only for live deployments
using encrypted variables; SSH is needed only for configured hooks. Run the
installer as your normal user; the default installation uses sudo.

## 2. Download and install a published release

Select an available version from [releases](https://github.com/pmelendez2/swarm_mgr/releases).
Run the matching block only after its assets have been published.

### AMD64

```bash
(
    VERSION=0.1.0
    NAME="swarm_mgr-$VERSION-x86_64-unknown-linux-gnu"
    BASE="https://github.com/pmelendez2/swarm_mgr/releases/download/v$VERSION"
    WORK=$(mktemp -d) || exit 1
    cd "$WORK" || exit 1
    curl -fLO "$BASE/$NAME.tar.gz" || exit 1
    curl -fLO "$BASE/$NAME.tar.gz.sha256" || exit 1
    sha256sum -c "$NAME.tar.gz.sha256" || exit 1
    tar -xzf "$NAME.tar.gz" || exit 1
    cd "$NAME" || exit 1
    bash scripts/install.sh || exit 1
    swarm_mgr --version
)
```

### ARM64

```bash
(
    VERSION=0.1.0
    NAME="swarm_mgr-$VERSION-aarch64-unknown-linux-gnu"
    BASE="https://github.com/pmelendez2/swarm_mgr/releases/download/v$VERSION"
    WORK=$(mktemp -d) || exit 1
    cd "$WORK" || exit 1
    curl -fLO "$BASE/$NAME.tar.gz" || exit 1
    curl -fLO "$BASE/$NAME.tar.gz.sha256" || exit 1
    sha256sum -c "$NAME.tar.gz.sha256" || exit 1
    tar -xzf "$NAME.tar.gz" || exit 1
    cd "$NAME" || exit 1
    bash scripts/install.sh || exit 1
    swarm_mgr --version
)
```

Keep the extracted directory for uninstallation. The installer creates
`~/.config/swarm_mgr/swarm.toml` with mode 600 if absent. Existing valid
configuration is preserved; invalid configuration blocks installation.

## 3. Configure and verify

Edit the example to match actual Compose paths, stack order, secrets and hooks.
See [configuration](../examples/CONFIG_TOML.md).

```bash
vi "$HOME/.config/swarm_mgr/swarm.toml"
swarm_mgr --validate-config
swarm_mgr --help
swarm_mgr -d all --dry-run
```

Validation does not verify Compose contents, manager access or AGE identities.
Dry-run does not contact external commands. Live deployment removes the
existing stack; review the preview and plan for service interruption.

## 4. Build from source

Install Rust, Cargo and a native C linker. In the source checkout:

```bash
bash scripts/build.sh native
bash scripts/install.sh
```

## 5. Alternate installation directory

Set `SWARM_MGR_INSTALL_DIR` to a writable directory and add it to PATH.
Use the same setting for uninstallation.

## 6. Uninstall

From the extracted archive or source checkout:

```bash
bash scripts/uninstall.sh
```

Only the installed binary is removed. Configuration and Swarm stacks remain.
See the [command reference](USAGE.md).
