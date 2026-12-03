#!/usr/bin/env python3
# SPDX-License-Identifier: MIT

import hashlib
import io
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class TestReleaseArtifacts(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)

        self.root = Path(temporary.name)
        self.dist = self.root / "dist"
        self.dist.mkdir()

        scripts = self.root / "scripts"
        scripts.mkdir()

        release = self.root / "release"
        release.mkdir()

        self.version = "0.1.0"
        (release / "VERSION").write_text(
            self.version + "\n"
        )

        for name in (
            "check-release-artifacts.sh",
            "check-package.py",
        ):
            shutil.copy2(ROOT / "scripts" / name, scripts)

        self.script = scripts / "check-release-artifacts.sh"

        self.archives = {}

        for arch, machine in (
            ("x86_64", 62),
            ("aarch64", 183),
        ):
            self.archives[arch] = self.create_package(
                arch, machine
            )

    def create_package(
        self, arch, machine, omit=None
    ):
        name = (
            f"swarm_mgr-{self.version}-"
            f"{arch}-unknown-linux-gnu"
        )

        archive = self.dist / f"{name}.tar.gz"

        required = (
            "LICENSE",
            "THIRD_PARTY_NOTICES.txt",
            "README.md",
            "VERSION.md",
            "AIUSAGE.md",
            "CODE_OF_CONDUCT.md",
            "docs/USAGE.md",
            "docs/DEVELOPMENT.md",
            "examples/CONFIG_TOML.md",
            "scripts/install.sh",
            "scripts/uninstall.sh",
            "examples/swarm_mgr.example.toml",
            "docs/INSTALLATION.md",
            f"docs/releases/{self.version}.md",
        )

        with tarfile.open(archive, "w:gz") as package:
            for filename in required:
                if filename == omit:
                    continue

                self.add_member(
                    package,
                    f"{name}/{filename}",
                    b"Synthetic test fixture\n",
                )

            binary = bytearray(64)
            binary[:4] = b"\x7fELF"
            binary[4:6] = b"\x02\x01"
            binary[18:20] = machine.to_bytes(
                2, "little"
            )

            self.add_member(
                package,
                f"{name}/bin/swarm_mgr",
                bytes(binary),
            )

        self.write_checksum(archive)

        return archive

    @staticmethod
    def add_member(package, name, content):
        member = tarfile.TarInfo(name)
        member.size = len(content)

        package.addfile(member, io.BytesIO(content))

    @staticmethod
    def checksum_path(archive):
        return archive.with_name(
            archive.name + ".sha256"
        )

    def write_checksum(self, archive):
        digest = hashlib.sha256(
            archive.read_bytes()
        ).hexdigest()

        self.checksum_path(archive).write_text(
            f"{digest}  {archive.name}\n"
        )

    def verify(self):
        return subprocess.run(
            ["bash", str(self.script)],
            capture_output=True,
            text=True,
        )

    def assert_rejected(self):
        result = self.verify()

        self.assertNotEqual(
            result.returncode,
            0,
            result.stdout + result.stderr,
        )

    def test_valid_artifacts(self):
        result = self.verify()

        self.assertEqual(
            result.returncode,
            0,
            result.stdout + result.stderr,
        )

        self.assertIn(
            "PASS: Exact four-file release artifact inventory",
            result.stdout,
        )

        self.assertIn(
            "PASS: Release artifact transfer verification",
            result.stdout,
        )

    def test_missing_archive(self):
        self.archives["x86_64"].unlink()
        self.assert_rejected()

    def test_missing_checksum(self):
        self.checksum_path(
            self.archives["x86_64"]
        ).unlink()

        self.assert_rejected()

    def test_unexpected_file(self):
        (self.dist / "unexpected.txt").write_text(
            "Synthetic fixture\n"
        )
        self.assert_rejected()

    def test_unexpected_directory(self):
        (self.dist / "unexpected").mkdir()
        self.assert_rejected()

    def test_unexpected_hidden_file(self):
        (self.dist / ".unexpected").touch()
        self.assert_rejected()

    def test_corrupted_archive(self):
        archive = self.archives["x86_64"]

        with archive.open("ab") as stream:
            stream.write(b"corrupted")

        self.assert_rejected()

    def test_corrupted_checksum(self):
        archive = self.archives["aarch64"]

        self.checksum_path(archive).write_text(
            f"{'0' * 64}  {archive.name}\n"
        )

        self.assert_rejected()

    def test_wrong_binary_architecture(self):
        self.create_package("aarch64", 62)
        self.assert_rejected()

    def test_missing_required_package_member(self):
        self.create_package(
            "x86_64", 62, omit="LICENSE"
        )
        self.assert_rejected()

    def test_invalid_archive_with_valid_checksum(self):
        archive = self.archives["x86_64"]

        archive.write_bytes(b"Not a tar archive")
        self.write_checksum(archive)

        self.assert_rejected()

    def test_symlink_artifact(self):
        archive = self.archives["x86_64"]
        target = self.root / "outside.tar.gz"

        archive.rename(target)
        archive.symlink_to(target)

        self.assert_rejected()

    def test_directory_instead_of_archive(self):
        archive = self.archives["aarch64"]

        archive.unlink()
        archive.mkdir()

        self.assert_rejected()


if __name__ == "__main__":
    unittest.main()
