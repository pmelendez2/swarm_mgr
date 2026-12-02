#!/usr/bin/env python3
import hashlib
from pathlib import Path
import tarfile
root = Path(__file__).resolve().parents[1]
version = (root / 'release/VERSION').read_text().strip()
for target, machine in [('x86_64-unknown-linux-gnu', 62),
                        ('aarch64-unknown-linux-gnu', 183)]:
    name = f'swarm_mgr-{version}-{target}'
    archive = root / 'dist' / f'{name}.tar.gz'
    checksum = archive.with_name(archive.name + '.sha256')
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == checksum.read_text().split()[0]
    with tarfile.open(archive) as tar:
        members = {m.name: m for m in tar.getmembers()}
        for member in members.values():
            assert not member.issym() and not member.islnk()
            assert member.name == name or member.name.startswith(name + '/')
            assert '..' not in Path(member.name).parts
        for required in ('LICENSE', 'THIRD_PARTY_NOTICES.txt', 'README.md',
                         'VERSION.md', 'AIUSAGE.md', 'CODE_OF_CONDUCT.md',
                         'docs/USAGE.md', 'docs/DEVELOPMENT.md',
                         'examples/CONFIG_TOML.md',
                         'scripts/install.sh',
                         'scripts/uninstall.sh', 'examples/swarm_mgr.example.toml',
                         'docs/INSTALLATION.md', f'docs/releases/{version}.md'):
            assert f'{name}/{required}' in members, required
        binary = tar.extractfile(f'{name}/bin/swarm_mgr').read()
        assert binary[:4] == b'\x7fELF' and binary[4:6] == b'\x02\x01'
        assert int.from_bytes(binary[18:20], 'little') == machine
    print(f'PASS: {archive.name}')
