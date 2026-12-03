#!/usr/bin/env bash
# SPDX-License-Identifier: MIT

set -euo pipefail

cd "$(dirname "$0")/.."

version=$(cat release/VERSION)

expected=$(
    for arch in aarch64 x86_64
    do
        package="swarm_mgr-${version}-${arch}"
        package="${package}-unknown-linux-gnu.tar.gz"
        printf '%s\n' "$package" "${package}.sha256"
    done | LC_ALL=C sort
)

actual=$(
    find dist -mindepth 1 -maxdepth 1 \
        -printf '%f\n' | LC_ALL=C sort
)

if [[ "$actual" != "$expected" ]]; then
    echo "ERROR: Unexpected release artifact inventory."
    echo "Expected:"
    printf '%s\n' "$expected"
    echo "Actual:"
    printf '%s\n' "$actual"
    exit 1
fi

for file in dist/*
do
    test -f "$file"
    test ! -L "$file"
done

echo "PASS: Exact four-file release artifact inventory"

python3 scripts/check-package.py

(
    cd dist
    sha256sum -c ./*.sha256
)

echo "PASS: Release artifact transfer verification"
