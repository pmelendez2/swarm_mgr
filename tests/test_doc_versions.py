# SPDX-License-Identifier: MIT
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    'versions', ROOT / 'scripts/manage_doc_versions.py')
versions = importlib.util.module_from_spec(spec)
spec.loader.exec_module(versions)


class VersionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        paths = ['Cargo.toml', 'Cargo.lock', 'release/VERSION',
                 *versions.REQUIRED]
        version = (ROOT / 'release/VERSION').read_text().strip()
        paths.append(f'docs/releases/{version}.md')
        for name in paths:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)

    def test_valid(self):
        self.assertEqual(versions.audit(self.root),
                         (ROOT / 'release/VERSION').read_text().strip())

    def test_stale_and_sync(self):
        file = self.root / 'VERSION.md'
        original = file.read_text()
        file.write_text(versions.MARKER.sub(
            '<!-- current-version:swarm_mgr -->9.9.9'
            '<!-- /current-version:swarm_mgr -->', original))
        with self.assertRaises(ValueError):
            versions.audit(self.root)
        versions.audit(self.root, sync=True)
        self.assertEqual(file.read_text(), original)

    def test_missing_marker(self):
        file = self.root / 'VERSION.md'
        file.write_text('# Version\n')
        with self.assertRaises(ValueError):
            versions.audit(self.root)

    def test_duplicate_marker(self):
        file = self.root / 'VERSION.md'
        file.write_text(file.read_text() * 2)
        with self.assertRaises(ValueError):
            versions.audit(self.root)

    def test_stale_installation(self):
        file = self.root / 'docs/INSTALLATION.md'
        file.write_text(file.read_text().replace(
            '    VERSION=' + (self.root / 'release/VERSION').read_text().strip(),
            '    VERSION=9.9.9'))
        with self.assertRaises(ValueError):
            versions.audit(self.root)

    def test_historical_preservation(self):
        file = self.root / 'docs/releases/0.0.1.md'
        original = '# Historical release v0.0.1\n'
        file.write_text(original)
        versions.audit(self.root, sync=True)
        self.assertEqual(file.read_text(), original)

    def test_cargo_mismatch(self):
        file = self.root / 'Cargo.toml'
        file.write_text(file.read_text().replace(
            'version = "' + (self.root / 'release/VERSION').read_text().strip()
            + '"', 'version = "9.9.9"'))
        with self.assertRaises(ValueError):
            versions.audit(self.root)
