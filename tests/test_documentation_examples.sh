#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
cargo build --locked
bin="$PWD/target/debug/swarm_mgr"
config="$PWD/examples/swarm_mgr.example.toml"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
for command in docker age ssh; do
    printf '#!/bin/sh\nprintf called > "$MOCK_EXTERNAL_LOG"\nexit 99\n' \
        > "$work/$command"
    chmod +x "$work/$command"
done
export MOCK_EXTERNAL_LOG="$work/external-called"
export PATH="$work:$PATH"
test "$("$bin" --version)" = "swarm_mgr $(cat release/VERSION)"
"$bin" -c "$config" --help
"$bin" -c "$config" --validate-config
"$bin" -c "$config" -d all --dry-run
"$bin" -c "$config" -r all --dry-run
SWARM_MGR_CONFIG="$config" "$bin" --validate-config
test ! -e "$MOCK_EXTERNAL_LOG"
printf 'PASS: Executable documentation examples\n'
