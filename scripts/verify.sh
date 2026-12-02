#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python3 -m unittest discover -s tests -p 'test_*.py'
python3 scripts/check-docs.py --strict-metadata
python3 scripts/check-doc-release.py
python3 scripts/check-release-notes.py
cargo fmt --all --check
cargo check --locked --all-targets
cargo clippy --locked --all-targets -- -D warnings
cargo test --locked --all-targets
bash tests/test_documentation_examples.sh
# Run documentation tests only for library targets.
metadata=$(cargo metadata --locked --no-deps --format-version 1)

if python3 -c '
import json
import sys

data = json.load(sys.stdin)
has_library = any(
    "lib" in target["kind"]
    for package in data["packages"]
    for target in package["targets"]
)
sys.exit(0 if has_library else 1)
' <<< "$metadata"; then
    cargo test --locked --doc
else
    echo "SKIP: Documentation tests (binary-only package)"
fi
cargo run --locked -- -c examples/swarm_mgr.example.toml --validate-config
bash scripts/audit-dependencies.sh
python3 scripts/generate-third-party-notices.py --check
for script in scripts/*.sh .githooks/pre-push; do bash -n "$script"; done
if command -v shellcheck >/dev/null; then
    shellcheck scripts/*.sh .githooks/pre-push
fi
