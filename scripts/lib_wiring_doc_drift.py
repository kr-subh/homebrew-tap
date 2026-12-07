#!/usr/bin/env python3
r"""Shared helpers for the wiring-state doc-drift suites.

Three suites pin an ``alert-canary.yml`` (or ``actionlint.yml``) wiring
claim to the workflow's actual state, in both directions: while the
workflow invokes none of a tested mode, the SLO doc and the runbook
must carry the "not yet wired" wording instead of a present-tense
coverage claim; once a wiring step lands, the not-yet wording must be
dropped in the same PR. Each suite detects the wiring act the same way
(a non-comment line of the workflow naming the mode), and each pins
its doc wording with the same whitespace-flexible re-wrap so a cosmetic
re-flow of a doc cannot fail a test.

The suites are:

- ``scripts/test_patrol_canary_wiring_doc_drift.py`` (patrol-liveness,
  #837 / PR #872)
- ``scripts/test_weekly_stale_wiring_doc_drift.py`` (weekly-liveness,
  PR #877)
- ``scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py``
  (PR-filter parity, #866)

Two of those three grew byte-identical copies of the helpers below,
which the jscpd ratchet (baseline 0) rejects on merge. This module is
the single home for them, following the ``lib_emit_summary`` pattern:
a sibling module under ``scripts/`` that the suites import directly,
because ``unittest_summary.sh`` discovers them with
``-s scripts``, which puts ``scripts/`` itself on ``sys.path``.
Importing a ``lib_`` module (not a ``test_`` module) keeps it out of
test discovery while keeping every user in the same directory, with no
``sys.path`` manipulation in the suites.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SLO_DOC = REPO_ROOT / "docs" / "slo.md"
RUNBOOK = REPO_ROOT / "runbooks" / "scheduled-workflow-failure.md"
ALERT_CANARY = REPO_ROOT / ".github" / "workflows" / "alert-canary.yml"


def invocation_lines(workflow_text: str, mode_re: re.Pattern[str]) -> list[str]:
    """Return non-comment lines of ``workflow_text`` naming ``mode_re``.

    A comment-only mention of the mode would satisfy the naive regex;
    only lines that are not YAML/bash comments count as the wiring act,
    so a rename or a different wiring shape still flips the state as
    long as an executed line calls the mode.
    """
    return [
        line
        for line in workflow_text.splitlines()
        if mode_re.search(line) and not line.lstrip().startswith("#")
    ]


def reflow_safe(phrase: str) -> re.Pattern[str]:
    r"""Compile ``phrase`` to a whitespace-flexible regex.

    Words are joined with ``\s+`` so a cosmetic re-wrap of the doc that
    keeps the same wording (line breaks inside a sentence) does not
    fail the pin; any wording change still does.
    """
    return re.compile(r"\s+".join(re.escape(word) for word in phrase.split()))


def read_wiring_state(mode_re: re.Pattern[str]) -> dict:
    """Read both docs and the alert canary, and decide the wiring state.

    Returns a dict with the two doc texts and the workflow text plus
    the boolean the suites branch on, so every wiring-state suite
    computes the state the same way (a suite that reads the files
    differently can disagree with its siblings about whether the step
    is wired). Keys: ``slo_text``, ``runbook_text``, ``canary_text``,
    ``wired``.
    """
    canary_text = ALERT_CANARY.read_text(encoding="utf-8")
    return {
        "slo_text": SLO_DOC.read_text(encoding="utf-8"),
        "runbook_text": RUNBOOK.read_text(encoding="utf-8"),
        "canary_text": canary_text,
        "wired": bool(invocation_lines(canary_text, mode_re)),
    }
