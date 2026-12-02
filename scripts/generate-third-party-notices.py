#!/usr/bin/env python3
# SPDX-License-Identifier: MIT

"""Collect license notices from locked Cargo dependency sources."""

import argparse
import json
from pathlib import Path
import subprocess
import tomllib


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "THIRD_PARTY_NOTICES.txt"


def generate():
    metadata = json.loads(subprocess.check_output(
        ["cargo", "metadata", "--locked", "--format-version", "1"],
        cwd=ROOT,
    ))

    lock = tomllib.loads((ROOT / "Cargo.lock").read_text())

    expected = {
        (item["name"], item["version"])
        for item in lock["package"]
        if item.get("source")
    }

    packages = sorted(
        (
            item for item in metadata["packages"]
            if item.get("source")
        ),
        key=lambda item: (item["name"], item["version"]),
    )

    actual = {
        (item["name"], item["version"])
        for item in packages
    }

    if expected != actual:
        raise SystemExit("Cargo metadata and lock inventory differ")

    sections = [
        "swarm_mgr third-party license notices",
        "",
        "Generated from locked Cargo dependency source packages.",
        "Includes build-time and target-specific dependencies.",
        "",
    ]

    for package in packages:
        name = package["name"]
        version = package["version"]
        license_name = package.get("license")
        source = Path(package["manifest_path"]).parent

        if not license_name and not package.get("license_file"):
            raise SystemExit(f"Missing license metadata: {name}")

        files = {
            path for path in source.iterdir()
            if path.is_file()
            and path.name.upper().startswith((
                "LICENSE", "LICENCE", "COPYING",
                "NOTICE", "COPYRIGHT", "UNLICENSE",
            ))
        }

        if package.get("license_file"):
            files.add(source / package["license_file"])

        if not files:
            raise SystemExit(
                f"No license notice files found: {name} {version}"
            )

        sections.extend([
            "=" * 72,
            f"{name} {version}",
            f"License: {license_name or 'See license file'}",
            "=" * 72,
            "",
        ])

        for path in sorted(files):
            sections.extend([
                f"--- {path.relative_to(source)} ---",
                path.read_text(encoding="utf-8").rstrip(),
                "",
            ])

    return "\n".join(sections).rstrip() + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()

    content = generate()

    if args.check:
        if not OUTPUT.is_file() or OUTPUT.read_text() != content:
            raise SystemExit("Third-party notices require regeneration")
        print("Third-party notices verified")
    else:
        OUTPUT.write_text(content)
        print(f"Generated {OUTPUT.name}")


if __name__ == "__main__":
    main()
