#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Validate source versions and synchronize explicitly marked references."""
import argparse
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).resolve().parents[1]
SEMVER = r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)'
MARKER = re.compile(
    r'<!-- current-version:swarm_mgr -->' + '(' + SEMVER + ')' +
    r'<!-- /current-version:swarm_mgr -->'
)
TOKEN = re.compile(r'<!--\s*/?current-version\b')
REQUIRED = {'README.md', 'VERSION.md', 'docs/INSTALLATION.md'}
SKIP = {'.git', 'target', 'dist', '__pycache__', 'node_modules'}


def audit(root, sync=False):
    version = (root / 'release/VERSION').read_text().strip()
    if not re.fullmatch(SEMVER, version):
        raise ValueError('Invalid release/VERSION')
    cargo = tomllib.loads((root / 'Cargo.toml').read_text())
    lock = tomllib.loads((root / 'Cargo.lock').read_text())
    local = [x['version'] for x in lock['package']
             if x['name'] == 'swarm_mgr' and 'source' not in x]
    if cargo['package']['version'] != version or local != [version]:
        raise ValueError('Cargo package/lock version mismatch')
    notes = root / f'docs/releases/{version}.md'
    if not notes.is_file() or f'v{version}' not in notes.read_text():
        raise ValueError('Missing matching release notes')
    changes = {}
    seen = set()
    for path in sorted(root.rglob('*.md')):
        rel = path.relative_to(root)
        if set(rel.parts) & SKIP:
            continue
        name = rel.as_posix()
        text = path.read_text()
        matches = list(MARKER.finditer(text))
        if len(TOKEN.findall(text)) != 2 * len(matches):
            raise ValueError(f'{name}: malformed version marker')
        if len(matches) != int(name in REQUIRED):
            raise ValueError(f'{name}: missing or unexpected version marker')
        if matches:
            seen.add(name)
            match = matches[0]
            line = text[text.rfind('\n', 0, match.start())+1:match.start()]
            if line != 'Development target: ':
                raise ValueError(f'{name}: misplaced version marker')
            if not sync and match[1] != version:
                raise ValueError(f'{name}: stale version {match[1]}')
            updated = MARKER.sub(
                lambda _: f'<!-- current-version:swarm_mgr -->{version}'
                          '<!-- /current-version:swarm_mgr -->', text)
            if name == 'docs/INSTALLATION.md':
                vals = re.findall(r'(?m)^    VERSION=(\S+)$', text)
                if len(vals) != 2 or any(not re.fullmatch(SEMVER, v)
                                         for v in vals):
                    raise ValueError('Invalid installation version examples')
                if not sync and vals != [version, version]:
                    raise ValueError('Stale installation version examples')
                updated = re.sub(r'(?m)^    VERSION=\S+$',
                                 f'    VERSION={version}', updated)
            if text != updated:
                changes[path] = updated
    if seen != REQUIRED:
        raise ValueError('Missing current-version documents')
    if sync:
        for path, value in changes.items():
            path.write_text(value)
    return version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', action='store_true')
    group.add_argument('--sync', action='store_true')
    args = parser.parse_args()
    try:
        print(f'Document versions: PASS ({audit(ROOT, args.sync)})')
    except (ValueError, OSError) as exc:
        raise SystemExit(str(exc)) from exc


if __name__ == '__main__':
    main()
