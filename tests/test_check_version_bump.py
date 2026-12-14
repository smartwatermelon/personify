"""Tests for scripts/check_version_bump.py (the pure decision function)."""

from __future__ import annotations

import importlib.util
import pathlib
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "check_version_bump.py"


def load_script():
    spec = importlib.util.spec_from_file_location("check_version_bump", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class VersionBumpCase(unittest.TestCase):
    def setUp(self):
        self.m = load_script()

    def test_shipping_change_without_bump_fails(self):
        problems = self.m.check(["SKILL.md", "README.md"], "3.0.1", "3.0.1")
        self.assertEqual(len(problems), 1)
        self.assertIn("SKILL.md", problems[0])
        self.assertNotIn("README.md", problems[0])

    def test_shipping_change_with_bump_passes(self):
        self.assertEqual(self.m.check(["SKILL.md"], "3.0.1", "3.0.2"), [])

    def test_minor_and_major_bumps_compare_numerically(self):
        self.assertEqual(self.m.check(["SKILL.md"], "3.0.9", "3.0.10"), [])
        self.assertEqual(self.m.check(["SKILL.md"], "3.9.0", "3.10.0"), [])

    def test_version_decrease_fails(self):
        problems = self.m.check(["SKILL.md"], "3.0.2", "3.0.1")
        self.assertEqual(len(problems), 1)
        self.assertIn("3.0.2", problems[0])
        self.assertIn("3.0.1", problems[0])

    def test_only_non_shipping_changes_pass_without_bump(self):
        paths = [
            "README.md",
            "CLAUDE.md",
            "docs/plans/x.md",
            "tests/test_x.py",
            ".github/workflows/validate.yml",
            ".github/dependabot.yml",
            "mcp-server/src/index.ts",
            "scripts/validate_skill.py",
            "scripts/check_version_bump.py",
        ]
        self.assertEqual(self.m.check(paths, "3.0.1", "3.0.1"), [])

    def test_new_file_under_shipping_path_counts(self):
        problems = self.m.check(["rules/new-rule.md"], "3.0.1", "3.0.1")
        self.assertIn("rules/new-rule.md", problems[0])

    def test_deleted_shipping_file_counts(self):
        # A deleted file is still just a changed path.
        problems = self.m.check(["scripts/length_check.py"], "3.0.1", "3.0.1")
        self.assertIn("scripts/length_check.py", problems[0])

    def test_unknown_path_fails_closed(self):
        problems = self.m.check(["brand-new-dir/thing.txt"], "3.0.1", "3.0.1")
        self.assertIn("brand-new-dir/thing.txt", problems[0])

    def test_manifests_ship(self):
        for path in (".claude-plugin/plugin.json", ".claude-plugin/marketplace.json"):
            self.assertTrue(self.m.check([path], "3.0.1", "3.0.1"), path)

    def test_no_changes_passes(self):
        self.assertEqual(self.m.check([], "3.0.1", "3.0.1"), [])

    def test_malformed_version_fails_with_message(self):
        for base, head in (("3.0", "3.0.1"), ("3.0.1", "3.0.\u0662"), ("3.0.1", "v3.0.2"), ("3.0.1", "")):
            problems = self.m.check(["SKILL.md"], base, head)
            self.assertEqual(len(problems), 1, (base, head))
            self.assertIn("not a valid X.Y.Z version", problems[0])

    def test_malformed_version_fails_even_without_shipping_change(self):
        problems = self.m.check(["README.md"], "3.0.1", "oops")
        self.assertIn("not a valid X.Y.Z version", problems[0])


if __name__ == "__main__":
    unittest.main()
