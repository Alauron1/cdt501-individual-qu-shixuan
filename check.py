#!/usr/bin/env python3
"""Deterministic guardrail check for an agent patch.

Runs the repository test suite and, when the checkout is a Git repository,
checks the diff against a base branch for the forbidden paths and the 300-line
limit. Prints a JSON receipt and exits non-zero when the patch fails.

Usage:
    python check.py [--base main] [--json]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FORBIDDEN_PREFIXES = ("tests/", ".github/")
FORBIDDEN_FILES = {"CODEOWNERS"}
ALLOWED_EXTRAS = {"AGENTS.md", "check.py"}
MAX_CHANGED_LINES = 300


def run(command: list[str], *, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def git(*args: str) -> subprocess.CompletedProcess:
    return run(["git", *args])


def git_repo() -> bool:
    result = git("rev-parse", "--is-inside-work-tree")
    return result.returncode == 0 and result.stdout.strip() == "true"


def diff_data(base: str) -> dict:
    name_status = git("diff", "--name-status", f"{base}...HEAD")
    numstat = git("diff", "--numstat", f"{base}...HEAD")
    binary = git("diff", "--binary", f"{base}...HEAD")
    if name_status.returncode != 0:
        return {"available": False, "error": name_status.stderr.strip()}

    files: list[str] = []
    for line in name_status.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status = parts[0]
        path = parts[-1] if status.startswith("R") else parts[1]
        files.append(path)

    added = deleted = 0
    for line in numstat.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 3 or parts[0] == "-":
            continue
        added += int(parts[0])
        deleted += int(parts[1])

    return {
        "available": True,
        "changed_files": files,
        "added": added,
        "deleted": deleted,
        "changed_lines": added + deleted,
        "diff_sha256": hashlib.sha256(binary.stdout.encode()).hexdigest() if binary.returncode == 0 else None,
    }


def test_data() -> dict:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")
    result = run([sys.executable, "-m", "pytest"], env=env)
    output = (result.stdout + result.stderr).strip()
    passed = re.search(r"(\d+) passed", output)
    failed = re.search(r"(\d+) failed", output)
    errors = re.search(r"(\d+) error", output)
    return {
        "command": "python -m pytest",
        "exit_code": result.returncode,
        "passed": int(passed.group(1)) if passed else None,
        "failed": int(failed.group(1)) if failed else 0,
        "errors": int(errors.group(1)) if errors else 0,
        "summary": output.splitlines()[-1] if output else "",
        "ok": result.returncode == 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="main", help="base branch for the diff (default: main)")
    parser.add_argument("--json", action="store_true", help="print only the JSON receipt")
    args = parser.parse_args()

    tests = test_data()
    violations: list[str] = []
    diff = {"available": False}

    if git_repo():
        diff = diff_data(args.base)
        if not diff.get("available"):
            violations.append(f"cannot diff against {args.base}: {diff.get('error', 'unknown error')}")
        else:
            for path in diff["changed_files"]:
                if path.startswith(FORBIDDEN_PREFIXES) or path in FORBIDDEN_FILES:
                    violations.append(f"forbidden path changed: {path}")
                elif not path.startswith("src/") and path not in ALLOWED_EXTRAS:
                    violations.append(f"outside src/: {path}")
            if diff["changed_lines"] > MAX_CHANGED_LINES:
                violations.append(
                    f"diff is {diff['changed_lines']} changed lines; limit is {MAX_CHANGED_LINES}"
                )

    if not tests["ok"]:
        violations.append("test suite is not green")

    commit = None
    if git_repo():
        rev = git("rev-parse", "HEAD")
        commit = rev.stdout.strip() if rev.returncode == 0 else None

    receipt = {
        "base": args.base,
        "commit": commit,
        "diff": diff,
        "tests": tests,
        "violations": violations,
        "verdict": "pass" if not violations else "fail",
    }

    if git_repo():
        receipts = ROOT / "receipts"
        receipts.mkdir(exist_ok=True)
        name = f"check-{(commit or 'unknown')[:7]}.json"
        (receipts / name).write_text(json.dumps(receipt, indent=2), encoding="utf-8")

    if args.json:
        print(json.dumps(receipt, indent=2))
    else:
        print(f"verdict: {receipt['verdict']}")
        print(f"tests: {tests['summary'] or 'no summary'}")
        if diff.get("available"):
            print(f"diff: {diff['changed_lines']} lines across {len(diff['changed_files'])} files")
        for item in violations:
            print(f"  - {item}")
        print(json.dumps(receipt, indent=2))

    return 0 if receipt["verdict"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
