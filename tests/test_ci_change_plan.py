#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import os
import subprocess
import tempfile
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from importlib.machinery import SourceFileLoader

ci = SourceFileLoader('ci_plan', str(Path(__file__).resolve().parents[1] / 'scripts' / 'ci-change-plan.py')).load_module()


class TestClassification(unittest.TestCase):
    def check(self, expected, *paths):
        self.assertEqual(ci.classify([('M', [p]) for p in paths]), expected)

    def test_docs(self):
        self.check('docs', 'README.md', 'docs/INSTALLATION.md')

    def test_release_workflow(self):
        self.check('full', '.github/workflows/release.yml')

    def test_app(self):
        self.check('full', 'src/docker.rs')

    def test_dependency(self):
        self.check('full', 'Cargo.lock')

    def test_schema(self):
        self.check('full', 'examples/swarm_mgr.example.toml')

    def test_build(self):
        self.check('full', '.cargo/config.toml')

    def test_scripts(self):
        self.check('full', 'scripts/package-release.sh')

    def test_mixed(self):
        self.check('full', 'README.md', 'src/config.rs')

    def test_unknown(self):
        self.check('full', 'mystery.toml')

    def test_rename_both_paths(self):
        self.assertEqual(ci.classify(ci.parse_diff(b'R100\0docs/old.md\0docs/new.md\0')), 'docs')
        self.assertEqual(ci.classify(ci.parse_diff(b'R100\0docs/old.md\0Cargo.toml\0')), 'full')

    def test_deleted_docs(self):
        self.assertEqual(ci.classify(ci.parse_diff(b'D\0docs/old.md\0')), 'docs')

    def test_script_is_not_docs_only(self):
        self.check('full', 'scripts/check-doc-release.py')

    def test_workflow_mixed_with_docs_is_full(self):
        self.check('full', 'README.md', '.github/workflows/ci.yml')

    def test_unexpected_status_fails_closed(self):
        self.assertEqual(ci.classify([('Z', ['README.md'])]), 'full')

    def test_empty(self):
        self.assertEqual(ci.classify([]), 'full')

    def test_fail_closed(self):
        self.check('full', '../unexpected.md')


class TestGitRanges(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        original = Path.cwd()
        os.chdir(self.temp.name)
        self.addCleanup(os.chdir, original)
        self.git('init', '-q', '-b', 'main')
        self.git('config', 'user.name', 'Example')
        self.git('config', 'user.email', 'example@example.com')
        self.git('config', 'commit.gpgsign', 'false')
        self.base = self.commit('README.md', 'initial')

    def git(self, *args):
        return subprocess.check_output(['git', *args], text=True).strip()

    def commit(self, path, content):
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content + '\n')
        self.git('add', '--', path)
        self.git('commit', '-qm', 'Synthetic change')
        return self.git('rev-parse', 'HEAD')

    def plan(self, expected, base, head, event='push'):
        self.assertEqual(ci.plan_changes(event, base, head)[0], expected)

    def test_docs_push(self):
        self.plan('docs', self.base, self.commit('README.md', 'updated'))

    def test_source_push(self):
        self.plan('full', self.base, self.commit('src/main.rs', 'source'))

    def test_multi_commit_push(self):
        middle = self.commit('src/main.rs', 'source')
        head = self.commit('README.md', 'updated')
        self.plan('full', self.base, head)
        self.plan('docs', middle, head)

    def test_docs_merge_push(self):
        self.git('switch', '-qc', 'feature')
        self.commit('README.md', 'updated')
        self.git('switch', '-q', 'main')
        before = self.commit('src/main.rs', 'main source')
        self.git('merge', '--no-ff', '-qm', 'Merge docs', 'feature')
        self.plan('docs', before, self.git('rev-parse', 'HEAD'))

    def test_pr_merge_base(self):
        self.git('switch', '-qc', 'feature')
        head = self.commit('README.md', 'updated')
        self.git('switch', '-q', 'main')
        before = self.commit('src/main.rs', 'main source')
        self.plan('docs', before, head, 'pull_request')
        self.plan('full', before, head)

    def test_invalid_ranges(self):
        for base in ('', '0' * 40, 'f' * 40):
            for event in ('push', 'pull_request'):
                self.plan('full', base, self.base, event)
        self.plan('full', self.base, 'missing')
        self.plan('full', self.base, self.base, 'unknown')
        self.plan('full', self.base, self.base)

    def test_type_change(self):
        self.assertEqual(ci.classify([('T', ['README.md'])]), 'full')

    def test_malformed_diff(self):
        with self.assertRaises(ValueError):
            ci.parse_diff(b'M\0README.md')
        self.assertEqual(ci.classify([('M', [])]), 'full')

    def test_cli_outputs_plan_and_checks_whitespace(self):
        script = Path(ci.__file__).resolve()
        head = self.commit('README.md', 'updated')
        output = Path('output.txt')
        args = [sys.executable, str(script), '--event', 'push', '--base',
                self.base, '--head', head, '--check-whitespace',
                '--github-output', str(output)]
        subprocess.run(args, check=True, capture_output=True)
        self.assertEqual(output.read_text(), 'plan=docs\n')
        head = self.commit('README.md', 'trailing space ')
        args[args.index('--head') + 1] = head
        result = subprocess.run(args, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(output.read_text(), 'plan=docs\n')


if __name__ == '__main__':
    unittest.main()
