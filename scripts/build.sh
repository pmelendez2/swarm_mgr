#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
case "${1:-native}" in
    native) cargo build --locked --release ;;
    all|amd64|arm64)
        if [[ $1 != arm64 ]]; then
            if [[ $(uname -m) == aarch64 ]]; then
                export CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER=x86_64-linux-gnu-gcc
            fi
            cargo build --locked --release --target x86_64-unknown-linux-gnu
        fi
        if [[ $1 != amd64 ]]; then
            if [[ $(uname -m) == x86_64 ]]; then
                export CARGO_TARGET_AARCH64_UNKNOWN_LINUX_GNU_LINKER=aarch64-linux-gnu-gcc
            fi
            cargo build --locked --release --target aarch64-unknown-linux-gnu
        fi ;;
    *) echo 'Usage: build.sh [native|amd64|arm64|all]' >&2; exit 2 ;;
esac
