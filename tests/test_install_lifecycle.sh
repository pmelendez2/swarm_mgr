#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root"
version=$(cat release/VERSION)
case $(uname -m) in
    x86_64) target=x86_64-unknown-linux-gnu ;;
    aarch64) target=aarch64-unknown-linux-gnu ;;
    *) echo 'Unsupported test architecture' >&2; exit 1 ;;
esac
name="swarm_mgr-$version-$target"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
export HOME="$work/home"
export SWARM_MGR_INSTALL_DIR="$work/bin"
unset SWARM_MGR_CONFIG
mkdir -p "$HOME"
tar -xzf "dist/$name.tar.gz" -C "$work"
cd "$work/$name"
bin="$SWARM_MGR_INSTALL_DIR/swarm_mgr"
config="$HOME/.config/swarm_mgr/swarm.toml"
echo '=== Fresh installation ==='
bash scripts/install.sh
test -x "$bin"
test "$(stat -c '%a' "$config")" = 600
cmp examples/swarm_mgr.example.toml "$config"
test "$("$bin" --version)" = "swarm_mgr $version"
"$bin" --validate-config
"$bin" --help
"$bin" -d all --dry-run
"$bin" -r all --dry-run
echo 'PASS: Fresh installation'
echo '=== Preserve existing configuration ==='
printf '\n# Synthetic user customization\n' >> "$config"
original=$(sha256sum "$config")
bash scripts/install.sh
test "$(sha256sum "$config")" = "$original"
echo 'PASS: Reinstallation preserves configuration'
echo '=== Reject invalid configuration ==='
cp "$config" "$work/valid-config"
printf '\ninvalid = [\n' >> "$config"
invalid=$(sha256sum "$config")
if bash scripts/install.sh; then
    echo 'ERROR: Invalid configuration accepted' >&2
    exit 1
fi
test "$(sha256sum "$config")" = "$invalid"
cp "$work/valid-config" "$config"
echo 'PASS: Invalid configuration rejected and preserved'
echo '=== Uninstallation ==='
original=$(sha256sum "$config")
bash scripts/uninstall.sh
test ! -e "$bin"
test "$(sha256sum "$config")" = "$original"
echo 'PASS: Uninstallation preserves configuration'
