#!/usr/bin/env python3
# SPDX-License-Identifier: MIT

import itertools
import os
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check-ci-results.sh"


class TestCIResults(unittest.TestCase):
    def run_gate(self, plan, verify, transfer):
        env = dict(
            os.environ,
            PLAN=plan,
            VERIFY=verify,
            TRANSFER=transfer,
        )
        return subprocess.run(
            ["bash", str(SCRIPT)],
            env=env,
            capture_output=True,
            text=True,
        )

    def test_complete_acceptance_matrix(self):
        plans = ("docs", "full", "", "unknown")
        results = (
            "success",
            "failure",
            "cancelled",
            "skipped",
            "",
        )
        accepted = {
            ("docs", "success", "skipped"),
            ("full", "success", "success"),
        }

        for values in itertools.product(
            plans, results, results
        ):
            with self.subTest(values=values):
                result = self.run_gate(*values)
                expected = values in accepted

                self.assertEqual(
                    result.returncode == 0,
                    expected,
                    result.stdout + result.stderr,
                )

    def test_missing_environment(self):
        env = os.environ.copy()

        for key in ("PLAN", "VERIFY", "TRANSFER"):
            env.pop(key, None)

        result = subprocess.run(
            ["bash", str(SCRIPT)],
            env=env,
            capture_output=True,
            text=True,
        )

        self.assertNotEqual(result.returncode, 0)

    def test_docs_acceptance_marker(self):
        result = self.run_gate(
            "docs", "success", "skipped"
        )

        self.assertEqual(result.returncode, 0)
        self.assertIn(
            "PASS: Required CI acceptance (docs)",
            result.stdout,
        )

    def test_full_acceptance_marker(self):
        result = self.run_gate(
            "full", "success", "success"
        )

        self.assertEqual(result.returncode, 0)
        self.assertIn(
            "PASS: Required CI acceptance (full)",
            result.stdout,
        )


if __name__ == "__main__":
    unittest.main()
