#!/usr/bin/env python3
"""Fail a pull request that changes a shipping file without raising `version`.

Usage: check_version_bump.py <base-ref>, from the repo root. check() is pure.
"""

from __future__ import annotations

import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

# The path rules. Fail closed: any path not listed here ships.
NON_SHIPPING = (
    ".github/*",  # workflows, dependabot.yml, CODEOWNERS, images
    "docs/*",
    "tests/*",
    "mcp-server/*",  # versioned on its own (CLAUDE.md)
    "scripts/validate_skill.py",
    "scripts/check_version_bump.py",
    "README.md",
    "CLAUDE.md",
    "LICENSE",
    ".gitignore",
    ".markdownlint.json",
)

VERSION_RE = re.compile(r"\A([0-9]+)\.([0-9]+)\.([0-9]+)\Z")


def is_shipping(path: str) -> bool:
    return not any(fnmatch.fnmatchcase(path, pattern) for pattern in NON_SHIPPING)


def parse(version: str) -> tuple[int, int, int] | None:
    match = VERSION_RE.match(version or "")
    return None if match is None else tuple(int(part) for part in match.groups())


def check(changed_paths: list[str], base_version: str, head_version: str) -> list[str]:
    """Return failure messages; an empty list means pass."""
    base, head = parse(base_version), parse(head_version)
    problems = [
        f"version {value!r} ({label}) is not a valid X.Y.Z version"
        for label, value, parsed in (
            ("base", base_version, base),
            ("head", head_version, head),
        )
        if parsed is None
    ]
    if problems:
        return problems
    shipping = sorted(p for p in changed_paths if is_shipping(p))
    if not shipping or head > base:
        return []
    listed = ", ".join(shipping)
    if head == base:
        return [
            f"shipping files changed but version stayed {head_version}: {listed}. "
            "Bump version in SKILL.md and .claude-plugin/plugin.json."
        ]
    return [
        f"version went down from {base_version} to {head_version} "
        f"while shipping files changed: {listed}."
    ]


def git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], capture_output=True, text=True, check=True
    ).stdout


def main() -> None:
    # Imported here so tests can load this file without scripts/ on sys.path.
    from validate_skill import frontmatter_of, frontmatter_version

    if len(sys.argv) != 2:
        sys.exit("usage: check_version_bump.py <base-ref>")
    base_ref = sys.argv[1]
    try:
        # --no-renames: a rename out of a shipping path shows as a deletion.
        changed = [p for p in git("diff", "--name-only", "--no-renames", "-z", base_ref, "HEAD").split("\0") if p]
        base_skill = git("show", f"{base_ref}:SKILL.md")
        base_plugin = git("show", f"{base_ref}:.claude-plugin/plugin.json")
    except subprocess.CalledProcessError as err:
        sys.exit(f"FAIL: git failed (is the base ref fetched?): {err.stderr or err}")
    head_skill = Path("SKILL.md").read_text(encoding="utf-8")
    head_plugin = Path(".claude-plugin/plugin.json").read_text(encoding="utf-8")

    def skill_version(text: str) -> str:
        front = frontmatter_of(text)
        return (frontmatter_version(front) if front is not None else "") or ""

    def plugin_version(text: str) -> str:
        try:
            return str(json.loads(text).get("version") or "")
        except (json.JSONDecodeError, AttributeError):
            return ""

    # Installs key off plugin.json; SKILL.md is checked too, so both must rise.
    problems = []
    for label, base_v, head_v in (
        ("SKILL.md", skill_version(base_skill), skill_version(head_skill)),
        (".claude-plugin/plugin.json", plugin_version(base_plugin), plugin_version(head_plugin)),
    ):
        problems += [f"{label}: {p}" for p in check(changed, base_v, head_v)]
    if skill_version(head_skill) != plugin_version(head_plugin):
        problems.append("head versions of SKILL.md and plugin.json differ (lockstep)")
    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    if problems:
        sys.exit(1)
    print(f"version check passed ({len(changed)} changed paths)")


if __name__ == "__main__":
    main()
