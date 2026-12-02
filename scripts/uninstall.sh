#!/usr/bin/env bash
set -euo pipefail
install_dir="${SWARM_MGR_INSTALL_DIR:-/usr/local/bin}"

if [[ "$install_dir" == /usr/local/bin ]]; then
    sudo rm -f -- "$install_dir/swarm_mgr"
else
    rm -f -- "$install_dir/swarm_mgr"
fi
printf 'User configuration and Swarm stacks preserved.\n'
