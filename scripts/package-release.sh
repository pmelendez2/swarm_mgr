#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
version=$(cat release/VERSION)
python3 scripts/check-release-notes.py
mkdir -p dist
for target in x86_64-unknown-linux-gnu aarch64-unknown-linux-gnu; do
    name="swarm_mgr-$version-$target"
    temp=$(mktemp -d)
    trap 'rm -rf -- "$temp"' EXIT
    mkdir -p "$temp/$name/bin" "$temp/$name/scripts"
    install -m 0755 "target/$target/release/swarm_mgr" "$temp/$name/bin/"
    cp -r LICENSE THIRD_PARTY_NOTICES.txt README.md VERSION.md \
        CODE_OF_CONDUCT.md AIUSAGE.md docs examples "$temp/$name/"
    cp scripts/{install,uninstall}.sh "$temp/$name/scripts/"
    tar -czf "dist/$name.tar.gz" -C "$temp" "$name"
    (cd dist; sha256sum "$name.tar.gz" > "$name.tar.gz.sha256")
    rm -rf -- "$temp"
    trap - EXIT
done
