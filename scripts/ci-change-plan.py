#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Conservatively classify PR and main push changes for isolated CI."""
from __future__ import annotations

import argparse
from pathlib import PurePosixPath
import re
import subprocess


def classify(status_paths: list[tuple[str, list[str]]]) -> str:
    if not status_paths:
        return 'full'
    for status, paths in status_paths:
        if not re.fullmatch(r'(?:[ADM]|[RC][0-9]{1,3})', status):
            return 'full'
        if len(paths) != (2 if status[0] in 'RC' else 1):
            return 'full'
        for path in paths:
            if (not path or path.startswith('/')
                    or '..' in PurePosixPath(path).parts):
                return 'full'
            if not (path.endswith('.md') or (
                    path.startswith('docs/') and path.endswith('.txt'))):
                return 'full'
    return 'docs'


def parse_diff(data: bytes) -> list[tuple[str, list[str]]]:
    if not data:
        return []
    if not data.endswith(b'\0'):
        raise ValueError('unterminated git diff output')
    fields = data.decode('utf-8').split('\0')[:-1]
    out = []
    i = 0
    while i < len(fields):
        status = fields[i]
        i += 1
        count = 2 if status[:1] in ('R', 'C') else 1
        if i + count > len(fields):
            raise ValueError('malformed git diff name/status output')
        paths = fields[i:i + count]
        i += count
        out.append((status, paths))
    return out


def git(*args: str) -> bytes:
    return subprocess.check_output(['git', *args], stderr=subprocess.PIPE)


def resolve(ref: str) -> str:
    if not ref or not ref.strip('0'):
        raise ValueError('missing commit reference')
    return git('rev-parse', '--verify', '--end-of-options',
               ref + '^{commit}').decode().strip()


def comparison(event: str, base: str, head: str) -> tuple[str, str]:
    before, after = resolve(base), resolve(head)
    if event == 'pull_request':
        before = git('merge-base', before, after).decode().strip()
    elif event == 'push':
        git('merge-base', '--is-ancestor', before, after)
    else:
        raise ValueError('unsupported event')
    return before, after


def plan_changes(event: str, base: str, head: str):
    """Return plan and resolved range; never skip builds on errors."""
    try:
        before, after = comparison(event, base, head)
        diff = git('diff', '--name-status', '-z', '--find-renames',
                   before, after, '--')
        return classify(parse_diff(diff)), (before, after)
    except (OSError, ValueError, subprocess.CalledProcessError):
        return 'full', None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--event', default='pull_request')
    parser.add_argument('--base', required=True)
    parser.add_argument('--head', required=True)
    parser.add_argument('--github-output')
    parser.add_argument('--check-whitespace', action='store_true')
    args = parser.parse_args()
    plan, commits = plan_changes(args.event, args.base, args.head)
    if commits is None:
        print('CI range unavailable; selecting full verification.')
    if args.check_whitespace:
        # Whitespace violations must fail CI, not silently change the plan.
        if commits is None:
            subprocess.run(['git', 'show', '--check', '--format=oneline',
                            'HEAD'], check=True)
        else:
            subprocess.run(['git', 'diff', '--check', *commits, '--'],
                           check=True)
    print(f'CI plan: {plan}')
    if args.github_output:
        with open(args.github_output, 'a', encoding='utf-8') as file:
            file.write(f'plan={plan}\n')


if __name__ == '__main__':
    main()
