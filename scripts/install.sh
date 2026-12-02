#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(id -u) != 0 ]] || { echo 'Run as your normal user.' >&2; exit 1; }
case $(uname -m) in
    x86_64) arch=x86_64-unknown-linux-gnu ;;
    aarch64) arch=aarch64-unknown-linux-gnu ;;
    *) echo 'Unsupported architecture' >&2; exit 1 ;;
esac
bin=bin/swarm_mgr
if [[ ! -f $bin ]]; then
    bin="target/$arch/release/swarm_mgr"
    [[ -f $bin ]] || bin=target/release/swarm_mgr
fi
[[ -x $bin ]] || { echo 'Build the application first.' >&2; exit 1; }
"$bin" --version
config="$HOME/.config/swarm_mgr/swarm.toml"
mkdir -p "$(dirname "$config")"
if [[ ! -e $config && ! -L $config ]]; then
    "$bin" -c examples/swarm_mgr.example.toml --validate-config
    (umask 077; set -o noclobber; cat examples/swarm_mgr.example.toml > "$config")
else
    "$bin" -c "$config" --validate-config
fi
install_dir="${SWARM_MGR_INSTALL_DIR:-/usr/local/bin}"
if [[ "$install_dir" == /usr/local/bin ]]; then
    sudo install -m 0755 "$bin" "$install_dir/swarm_mgr"
else
    mkdir -p "$install_dir"
    install -m 0755 "$bin" "$install_dir/swarm_mgr"
fi
printf 'Installed binary: %s/swarm_mgr\n' "$install_dir"
printf 'Configuration: %s\nEdit before starting stacks.\n' "$config"
