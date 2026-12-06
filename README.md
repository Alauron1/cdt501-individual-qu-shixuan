# patchguard-demo

A small, dependency-free Python library used as the **fixture surface** for a course
project on issue-to-PR agents. A new issue is opened, an agent writes a patch,
commits it, opens a pull request, and a maintainer reviews it.

The code is deliberately mundane: four pure modules with real edge cases
(display widths, half-open intervals, SemVer precedence, deep merging). That is
the point — the library exists so the pipeline and its verification gates have
something deterministic to run against.

## Why a fixture repository

The issues in this repository are **fixtures**, not organic bug reports. Each one
is designed to exercise a specific bug class, and each has a known-good patch kept
off the agent's branches. This makes the demo repeatable and lets us report a
pass rate instead of an anecdote. Nothing here is presented as a real-world bug
corpus.

## Layout

```
src/patchguard/     library under test (the only place the agent may edit)
tests/             test suite that grades the patch; off-limits to the agent
verification/      held-out cases, mutant manifests and receipt schema
pipeline/          issue -> patch -> PR worker (see pipeline/README.md)
docs/GUARDRAILS.md rules the agent cannot edit
```

## Run the suite

```bash
python -m venv .venv
.venv/bin/pip install pytest
.venv/bin/python -m pytest
```

Expected: 48 passed in well under a second.

## The pipeline

```
issues.opened webhook -> queue -> worker
  -> fresh clone of main
  -> read issue and thread -> reproduce with a failing test
  -> patch src/ -> run full suite
  -> commit -> push agent/issue-<n>
  -> gh pr create --base main --head agent/issue-<n>
  -> comment the PR link on the issue -> stop
```

The worker never pushes to `main`, never edits `tests/` or `.github/`, and stops
after one PR per issue so the maintainer can review before the next change starts.

## Verification receipts

The accompanying study argues that an agent's own tests cannot serve as the
criterion for its own patch, and defines three layers of isolation:

| Layer | Isolation | What it does |
|---|---|---|
| 1. Clean replay | authority | apply source hunks only; run the tests that existed before the patch |
| 2. Pre-registered criteria | temporal | held-out cases and mutant manifests locked before the patch exists |
| 3. Test-change audit | information | read the diff only; classify test edits into five risk classes |

Each patch gets a four-field receipt: baseline test status, mutation kill rate,
held-out results, and test-change risk items. The receipt maps to a three-level
verdict (merge / review / reject).

See `verification/README.md` for the schema and `docs/GUARDRAILS.md` for the
rules the worker enforces. `AGENTS.md` is the short operating instruction for
the coding agent.

## Submission check

Run the suite and the guardrail check from the repository root:

```bash
python -m pytest
python check.py --base main
```

`check.py` prints a JSON receipt with the test result, the changed files, the
diff size and any guardrail violation; it exits non-zero when the patch fails.

## Status

The library, its test suite, the guardrail documents, the webhook receiver, the
worker and the deterministic merger are in place. The three verification layers
are still design work: Layer 1 runs in a weaker form, and Layers 2–3 are not
implemented.
