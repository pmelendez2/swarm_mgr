#!/usr/bin/env bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
[[ -z $(git status --porcelain) ]] || { echo 'Clean worktree required'; exit 1; }
python3 scripts/check-privacy.py
python3 scripts/check-release-notes.py
python3 scripts/check-docs.py --strict-metadata
python3 scripts/check-doc-release.py
python3 -m unittest discover -s tests -p 'test_documentation.py'
if command -v gitleaks >/dev/null; then
    gitleaks git --redact=100 .
else
    docker run --rm -v "$PWD:/work:ro" -w /work \
        ghcr.io/gitleaks/gitleaks:v8.30.1 git --redact=100 .
fi
git show --check --format=oneline HEAD
