#!/usr/bin/env python3
import pathlib
import re
import tomllib
root = pathlib.Path(__file__).resolve().parents[1]
version = (root / 'release/VERSION').read_text().strip()
assert re.fullmatch(r'\d+\.\d+\.\d+', version)
manifest = tomllib.loads((root / 'Cargo.toml').read_text())
assert manifest['package']['version'] == version
lock = tomllib.loads((root / 'Cargo.lock').read_text())
assert any(p['name'] == 'swarm_mgr' and p['version'] == version
           for p in lock['package'])
notes = (root / f'docs/releases/{version}.md').read_text()
assert f'v{version}' in notes
for issue in range(1, 13):
    assert re.search(rf'/issues/{issue}\)', notes), issue
print(f'Release notes and version validated: {version}')
