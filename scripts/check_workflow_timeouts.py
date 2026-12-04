#!/usr/bin/env python3
"""Gate: every normal workflow job declares ``timeout-minutes``.

GitHub's default job timeout is 360 minutes. #788/#789 added
``timeout-minutes`` to codeql.yml and pr-verifier.yml after exactly that
default let a hung job bill a runner for six hours, but three normal jobs
in this repository still have no cap (brew-ci.yml's ``detect-changes`` and
``brew-ci-gate``, validate-formulae.yml's ``detect-changes``). This gate
fails CI when any *normal* job (one that is not a reusable-workflow
caller) omits ``timeout-minutes``, so the gap cannot quietly reopen when
the next workflow is added — same discipline as
``scripts/check_workflow_paths.py`` for path filters.

Jobs whose body is a ``uses:`` call to a reusable workflow are exempt by
construction: GitHub rejects ``timeout-minutes`` on a calling job
(actionlint: "only following keys are allowed: name, uses, with, secrets,
needs, if, and permissions"), so their cap must live in the reusable
workflow itself (kubestellar/infra for this tap).

No third-party YAML parser is needed: the extraction is line-based and
deliberately conservative. A job's properties are the lines indented
exactly four spaces under a two-space job key inside the top-level
``jobs:`` block.

Usage: ``python3 scripts/check_workflow_timeouts.py [--root DIR]``
"""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

WORKFLOW_DIR = ".github/workflows"

JOBS_LINE_RE = re.compile(r"^jobs:\s*(?:#.*)?$")
JOB_KEY_RE = re.compile(r"^  ([A-Za-z_][\w-]*):\s*(?:#.*)?$")
JOB_PROP_RE = re.compile(r"^    ([A-Za-z_][\w-]*):")


def jobs_with_properties(text: str) -> dict[str, set[str]]:
    """Map each job in a workflow body to the property keys it declares.

    Only properties indented exactly four spaces under a two-space job key
    count: deeper lines belong to a property's value (a step's ``uses:``,
    a matrix entry, …) and must not be mistaken for job-level keys.
    """
    lines = text.splitlines()
    try:
        jobs_idx = next(i for i, line in enumerate(lines) if JOBS_LINE_RE.match(line))
    except StopIteration:
        return {}
    jobs: dict[str, set[str]] = {}
    current: str | None = None
    for line in lines[jobs_idx + 1 :]:
        job_match = JOB_KEY_RE.match(line)
        if job_match:
            current = job_match.group(1)
            jobs[current] = set()
            continue
        if current is None:
            continue
        prop_match = JOB_PROP_RE.match(line)
        if prop_match:
            jobs[current].add(prop_match.group(1))
    return jobs


def missing_timeouts(text: str) -> list[str]:
    """Return the names of normal jobs that omit ``timeout-minutes``."""
    missing: list[str] = []
    for job, props in jobs_with_properties(text).items():
        if "uses" in props:
            continue  # reusable-workflow caller: the cap lives in the callee
        if "timeout-minutes" not in props:
            missing.append(job)
    return missing


def check_all(root: Path) -> list[str]:
    """Human-readable violations for every workflow under root (empty = clean)."""
    violations: list[str] = []
    wf_dir = root / WORKFLOW_DIR
    for path in sorted(wf_dir.glob("*.yml")) + sorted(wf_dir.glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        for job in missing_timeouts(text):
            violations.append(f"{os.path.relpath(path, root)}: job '{job}' has no timeout-minutes")
    return violations


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default=".", help="repository root (default: cwd)")
    root = Path(parser.parse_args(argv).root).resolve()
    violations = check_all(root)
    if not violations:
        print("workflow job-timeout gate: OK")
        return 0
    print("workflow job-timeout gate: FAIL", file=sys.stderr)
    print(
        "Each listed job runs for GitHub's 360-minute default when it hangs. "
        "Give it a `timeout-minutes:`. A job that calls a reusable workflow "
        "cannot take the key; cap those in the reusable workflow itself "
        "(kubestellar/infra for this tap).",
        file=sys.stderr,
    )
    for line in violations:
        print(f"  {line}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
