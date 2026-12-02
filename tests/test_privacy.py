#!/usr/bin/env python3
# SPDX-License-Identifier: MIT

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCANNER = (
    Path(__file__).resolve().parents[1]
    / "scripts/check-privacy.py"
)


class PrivacyTests(unittest.TestCase):
    def scan(self, files, identifiers=None):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            for name, content in files.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(content)

            if identifiers is not None:
                path = root / ".privacy-identifiers.local"
                path.write_text(identifiers)

            return subprocess.run(
                [sys.executable, str(SCANNER), "--worktree"],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )

    def test_generic_example(self):
        result = self.scan({
            "example.toml": 'host = "example.com"\n',
        })
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_private_ipv4_ranges(self):
        addresses = [
            ".".join(parts)
            for parts in (
                ("10", "1", "2", "3"),
                ("172", "16", "2", "3"),
                ("172", "31", "2", "3"),
                ("192", "168", "2", "3"),
            )
        ]

        for address in addresses:
            with self.subTest(address=address):
                result = self.scan({"sample.txt": address})
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Private IPv4", result.stdout)

    def test_documentation_address(self):
        result = self.scan({"sample.txt": "192.0.2.10"})
        self.assertEqual(result.returncode, 0)

    def test_private_home_path(self):
        value = "/" + "home" + "/example-user/document"
        result = self.scan({"sample.txt": value})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Personal home path", result.stdout)

    def test_private_domain(self):
        value = "example." + "home" + ".arpa"
        result = self.scan({"sample.txt": value})
        self.assertNotEqual(result.returncode, 0)

    def test_private_key_marker(self):
        value = "BEGIN " + "EXAMPLE " + "PRIVATE KEY"
        result = self.scan({"sample.txt": value})
        self.assertNotEqual(result.returncode, 0)

    def test_prohibited_configuration(self):
        result = self.scan({"swarm_mgr.toml": "# example"})
        self.assertNotEqual(result.returncode, 0)

    def test_prohibited_key_file(self):
        result = self.scan({"example.pem": "synthetic"})
        self.assertNotEqual(result.returncode, 0)

    def test_local_identifier(self):
        result = self.scan(
            {"sample.txt": "synthetic-host-marker"},
            "synthetic-host-marker\n",
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Private identifier", result.stdout)

    def test_local_identifier_file_excluded(self):
        result = self.scan(
            {"sample.txt": "example.com"},
            "synthetic-host-marker\n",
        )
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
