# SPDX-License-Identifier: MIT
"""Check user documentation against the supported project contract."""
import re
from pathlib import Path
import unittest
import tomllib
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
REQUIRED = {
    'README.md': ['Installation', 'Features', 'Get started',
                  'Project scope and limitations', 'Software versions'],
    'VERSION.md': [], 'AIUSAGE.md': ['Contribution requirements'],
    'CODE_OF_CONDUCT.md': [],
    'docs/INSTALLATION.md': ['1. Prerequisites', 'AMD64', 'ARM64',
                             '3. Configure and verify', '6. Uninstall'],
    'docs/USAGE.md': ['Commands', 'Options', 'Examples', 'Operation results'],
    'docs/DEVELOPMENT.md': ['Documentation verification', 'Version management'],
    'examples/CONFIG_TOML.md': ['Complete example', 'Configuration file'],
}
FLAGS = {'-h', '-V', '-l', '-d', '-r', '-c', '--help', '--version', '--list',
         '--deploy', '--remove', '--secrets-file', '--identity-file', '--config', '--dry-run', '--validate-config'}


def fenced(text, lang):
    return re.findall(r'^```' + lang + r'\n(.*?)^```\s*$', text,
                      re.M | re.S)


def prose(text):
    return re.sub(r'^```[^\n]*\n.*?^```\s*$', '', text, flags=re.M | re.S)


def check_tables(text):
    widths = []
    for line in prose(text).splitlines() + ['']:
        if line.startswith('|'):
            if not line.endswith('|'):
                raise ValueError('Unclosed table row')
            widths.append(len(line.split('|')) - 2)
        elif widths:
            if len(widths) < 2 or len(set(widths)) != 1:
                raise ValueError('Invalid Markdown table')
            widths = []


def check_commands(text):
    for line in text.splitlines():
        for command in re.findall(r'`(swarm_mgr[^`]*?)`', line):
            for flag in re.findall(r'(?<!\S)--?[A-Za-z][\w-]*', command):
                if flag not in FLAGS:
                    raise ValueError(f'Unsupported CLI option: {flag}')
        if line.startswith('swarm_mgr '):
            for flag in re.findall(r'(?<!\S)--?[A-Za-z][\w-]*', line):
                if flag not in FLAGS:
                    raise ValueError(f'Unsupported CLI option: {flag}')


def check_install(text, version):
    for target in ('x86_64-unknown-linux-gnu', 'aarch64-unknown-linux-gnu'):
        blocks = [b for b in fenced(text, 'bash') if target in b]
        if len(blocks) != 1:
            raise ValueError(f'Missing installation block: {target}')
        for required in (f'VERSION={version}',
                         f'NAME="swarm_mgr-$VERSION-{target}"',
                         'sha256sum -c "$NAME.tar.gz.sha256" || exit 1',
                         'tar -xzf "$NAME.tar.gz" || exit 1',
                         'bash scripts/install.sh || exit 1'):
            if required not in blocks[0]:
                raise ValueError(f'Incorrect installation: {required}')


def check_example(text, expected):
    blocks = fenced(text, 'toml')
    if len(blocks) != 1 or blocks[0].rstrip() != expected.rstrip():
        raise ValueError('Embedded TOML differs from distributed example')
    cfg = tomllib.loads(blocks[0])
    if set(cfg) != {'stack_order', 'secrets', 'stacks', 'hooks'}:
        raise ValueError('Unexpected TOML sections')
    if set(cfg['stack_order']) != set(cfg['stacks']):
        raise ValueError('Incorrect stack order')
    if len(cfg['stack_order']) != len(cfg['stacks']):
        raise ValueError('Duplicate stack order')
    for name, stack in cfg['stacks'].items():
        if name == 'all' or not {'compose', 'host'} <= set(stack):
            raise ValueError('Incorrect stack definition')
        if set(stack) - {'compose', 'host', 'env', 'secrets',
                         'secret_file', 'post_deploy'}:
            raise ValueError('Unknown stack field')
        if not set(stack.get('post_deploy', [])) <= set(cfg['hooks']):
            raise ValueError('Unknown hook')


def check_links(root, path, text):
    for dest in re.findall(r'\[[^\]\n]+\]\(([^)]+)\)', prose(text)):
        if '://' in dest or dest.startswith('mailto:'):
            continue
        filename, _, anchor = unquote(dest).partition('#')
        target = path.parent / filename if filename else path
        if not target.exists():
            raise ValueError(f'Broken link: {dest}')
        if anchor:
            headings = re.findall(r'^#+\s+(.+)$', prose(target.read_text()), re.M)
            slugs = {re.sub(r'[^\w\- ]', '', h.lower()).replace(' ', '-')
                     for h in headings}
            if anchor not in slugs:
                raise ValueError(f'Broken anchor: {dest}')


class DocumentationTests(unittest.TestCase):
    def test_inventory_structure_and_links(self):
        for name, headings in REQUIRED.items():
            with self.subTest(name=name):
                path = ROOT / name
                text = path.read_text()
                self.assertIn('**Purpose:**', text)
                self.assertIn('**Intended audience:**', text)
                self.assertEqual(len(re.findall(r'^```', text, re.M)) % 2, 0)
                for heading in headings:
                    self.assertRegex(text, r'(?m)^#{2,3} ' + re.escape(heading))
                check_tables(text)
                check_links(ROOT, path, text)
        self.assertFalse((ROOT / 'examples/README.md').exists())
        readme = (ROOT / 'README.md').read_text()
        for name in REQUIRED.keys() - {'README.md'}:
            self.assertIn(f']({name})', readme)

    def test_cli_contract(self):
        for name in ('README.md', 'docs/USAGE.md', 'docs/INSTALLATION.md',
                     'examples/CONFIG_TOML.md'):
            check_commands((ROOT / name).read_text())
        usage = (ROOT / 'docs/USAGE.md').read_text()
        for flag in FLAGS:
            self.assertIn(flag, usage)

    def test_installation(self):
        text = (ROOT / 'docs/INSTALLATION.md').read_text()
        check_install(text, (ROOT / 'release/VERSION').read_text().strip())
        self.assertNotIn('migration', text.lower())

    def test_example(self):
        check_example((ROOT / 'examples/CONFIG_TOML.md').read_text(),
                      (ROOT / 'examples/swarm_mgr.example.toml').read_text())

    def test_negative_table(self):
        with self.assertRaises(ValueError):
            check_tables('| A | B |\n| --- | --- |\n| wrong |')

    def test_negative_command(self):
        with self.assertRaises(ValueError):
            check_commands('`swarm_mgr --unsupported`')

    def test_negative_install(self):
        text = (ROOT / 'docs/INSTALLATION.md').read_text()
        with self.assertRaises(ValueError):
            check_install(text.replace('aarch64-unknown-linux-gnu', 'arm64'),
                          (ROOT / 'release/VERSION').read_text().strip())

    def test_negative_example(self):
        text = (ROOT / 'examples/CONFIG_TOML.md').read_text()
        expected = (ROOT / 'examples/swarm_mgr.example.toml').read_text()
        with self.assertRaises(ValueError):
            check_example(text.replace('compose =', 'bad_field ='), expected)

    def test_negative_link_and_anchor(self):
        for link in ('missing-file.md', 'README.md#not-a-real-heading'):
            with self.assertRaises(ValueError):
                check_links(ROOT, ROOT / 'README.md', f'[bad]({link})')
