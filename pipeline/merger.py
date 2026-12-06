#!/usr/bin/env python3
"""Deterministic merge step for approved pull requests.

Approval is a human decision; merging is mechanical. This module does not reason
about the diff -- it checks that the pull request is open, not a draft, and that
every reported check is green, then squashes it and closes the loop on the issue.
"""

from __future__ import annotations

import json
import os
import re
import subprocess

REPO = os.environ.get("PIPELINE_REPO", "AIYoukai/patchguard-demo")
DRY_RUN = os.environ.get("PIPELINE_MERGE_DRY_RUN") == "1"

GREEN = {"SUCCESS", "SKIPPED", "NEUTRAL"}


def _gh(*args: str) -> str:
    result = subprocess.run(
        ["gh", *args],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or f"gh exited {result.returncode}")
    return result.stdout.strip()


def _checks_green(rollup: list[dict]) -> tuple[bool, str]:
    if not rollup:
        return False, "no checks reported yet"
    for item in rollup:
        status = item.get("conclusion") or item.get("state") or ""
        if status not in GREEN:
            name = item.get("name") or item.get("context") or "check"
            return False, f"{name}={status or 'pending'}"
    return True, f"{len(rollup)} checks green"


def merge_approved(number: int, reviewer: str) -> str:
    raw = _gh(
        "pr", "view", str(number), "--repo", REPO, "--json",
        "state,isDraft,mergeable,statusCheckRollup,headRefName,body",
    )
    data = json.loads(raw)

    if data["state"] != "OPEN":
        return f"not open (state={data['state']})"
    if data.get("isDraft"):
        return "still a draft"
    if data.get("mergeable") == "CONFLICTING":
        return "merge conflict"

    ok, detail = _checks_green(data.get("statusCheckRollup") or [])
    if not ok:
        return f"checks not green: {detail}"

    if DRY_RUN:
        return f"would squash-merge (dry run, {detail})"

    _gh("pr", "merge", str(number), "--repo", REPO, "--squash", "--delete-branch")

    merged = json.loads(
        _gh("pr", "view", str(number), "--repo", REPO, "--json", "mergeCommit,mergedAt")
    )
    sha = ((merged.get("mergeCommit") or {}).get("oid") or "")[:7]

    match = re.search(r"(?:closes|fixes|resolves)\s+#(\d+)", data.get("body") or "", re.I)
    if match:
        _gh(
            "issue", "comment", match.group(1), "--repo", REPO,
            "--body", f"Merged as {sha} after approval by @{reviewer}.",
        )

    return f"merged as {sha}, branch {data['headRefName']} deleted"


if __name__ == "__main__":
    import sys

    reviewer = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("USER", "unknown")
    print(merge_approved(int(sys.argv[1]), reviewer))
