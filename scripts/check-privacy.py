#!/usr/bin/env python3
# SPDX-License-Identifier: MIT

"""Validate public repository files for private infrastructure data."""

import argparse
import ipaddress
import os
from pathlib import Path
import re
import subprocess

PRIVATE_NETWORKS = tuple(
    ipaddress.ip_network(network)
    for network in (
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
    )
)

PROHIBITED_SUFFIXES = {
    ".age", ".agekey", ".pem", ".key", ".zip",
    ".p8", ".p12", ".pfx", ".secret", ".secrets",
    ".sqlite", ".sqlite3", ".db", ".env",
}

PROHIBITED_DIRECTORIES = {
    "private", "keys", "secrets", ".ssh",
}

PATTERNS = {
    "Personal home path": r"/(?:home|Users)/[^/\s]+/",
    "Private domain": r"\.home\.arpa\b",
    "Private key marker": r"BEGIN [A-Z ]*PRIVATE KEY",
}

IP_PATTERN = re.compile(
    r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])"
)


def private_address(value):
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False

    return any(address in network for network in PRIVATE_NETWORKS)


def tracked_paths():
    output = subprocess.check_output(
        ["git", "ls-files", "-z"]
    )
    return [
        Path(name)
        for name in os.fsdecode(output).split("\0")
        if name
    ]


def candidate_paths():
    excluded = {
        ".git", "target", "dist", "__pycache__",
    }

    return sorted(
        path for path in Path(".").rglob("*")
        if (path.is_file() or path.is_symlink())
        and not excluded.intersection(path.parts)
        and path.suffix != ".zip"
        and path.name != "implementation-source.txt"
        and path.name != ".privacy-identifiers.local"
    )


def local_identifiers():
    path = Path(".privacy-identifiers.local")

    if not path.is_file():
        return []

    return [
        line.strip()
        for line in path.read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--worktree", action="store_true")
    args = parser.parse_args()

    paths = candidate_paths() if args.worktree else tracked_paths()

    identifiers = local_identifiers()
    failures = 0

    for path in paths:
        if (
            path.is_symlink()
            or path.suffix.lower() in PROHIBITED_SUFFIXES
            or PROHIBITED_DIRECTORIES.intersection(path.parts)
            or path.name.startswith(".env")
            or path.name.endswith(".local.toml")
            or path.name in {
                "swarm_mgr.toml", "swarm.toml",
                "implementation-source.txt",
                ".privacy-identifiers.local",
            }
        ):
            print(f"ERROR: Prohibited path: {path}")
            failures += 1
            continue

        if not path.is_file():
            print(f"ERROR: Missing file: {path}")
            failures += 1
            continue

        if path == Path("scripts/check-privacy.py"):
            continue

        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeError:
            print(f"ERROR: Unexpected binary file: {path}")
            failures += 1
            continue

        for number, line in enumerate(text.splitlines(), 1):
            for label, pattern in PATTERNS.items():
                if re.search(pattern, line, re.IGNORECASE):
                    print(f"ERROR: {path}:{number}: {label}")
                    failures += 1

            if any(
                private_address(value)
                for value in IP_PATTERN.findall(line)
            ):
                print(f"ERROR: {path}:{number}: Private IPv4")
                failures += 1

            if any(
                value.casefold() in line.casefold()
                for value in identifiers
            ):
                print(f"ERROR: {path}:{number}: Private identifier")
                failures += 1

    print(f"Privacy scan: {len(paths)} files")
    print(f"Privacy findings: {failures}")

    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
