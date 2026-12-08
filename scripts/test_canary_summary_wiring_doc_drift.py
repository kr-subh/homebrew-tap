#!/usr/bin/env python3
r"""Drift tests pinning the canary-summary record's coverage claim to
``alert-canary.yml``'s actual wiring state.

The ``canary-summary`` mode of ``scripts/workflow_failure_notify.sh``
emits the bounded ``CANARY_SUMMARY:`` record (status, run_count,
window_hours, action) so a green canary run leaves a grep-able outcome
behind and a dead query cannot read as a healthy window. The mode's
contract is behavior-tested in
``scripts/test_workflow_failure_notify_canary_summary.sh``; the
workflow step that would invoke it lives under
``.github/workflows/alert-canary.yml`` (an ``if: always()`` step, the
same final-record shape ``startup-failure-patrol.yml``'s summary step
takes) and needs a workflows-capable lane, so the step is pending and
``docs/slo.md``'s Alert-canary health entry documents it as such.

This suite is the missing third member of the wiring-doc drift family:
``scripts/test_patrol_canary_wiring_doc_drift.py`` holds the
patrol-liveness half and ``scripts/test_weekly_stale_wiring_doc_drift.py``
holds the weekly-liveness half, but the canary-summary half's pending
wording was held by nothing - the slo.md entry could silently rot in
either direction (a landed step still described as unwired, or
present-tense coverage while no step exists) with no failing test
(issue #901).

Both directions are pinned, the same shape:

- while no executed line of ``alert-canary.yml`` invokes the mode, the
  slo.md entry must carry the not-yet wording anchored to its own
  subject;
- once a step invokes ``canary-summary``, the not-yet wording must be
  dropped in the same PR that lands it.

The pending pin is anchored to the Alert-canary health entry's own
subject on BOTH sides of the flip (#892, the #884 class): docs/slo.md
carries several near-identical "not yet invoked/wired" clauses whose
own steps stay genuinely unwired (patrol-canary, weekly-stale), and an
un-anchored wired-branch assertNotRegex scans the whole document, so
the day this entry flips a sibling entry's correct pending clause
fails the suite on a doc that is right. The parity suite
false-positived on exactly that shape the day its wiring landed (#884,
fixed by #891). The pin pairs the clause with this entry's own
subject - the ``CANARY_SUMMARY:`` record name - so a sibling entry's
clause cannot satisfy or trip either branch.

The runbook carries no canary-summary clause of its own (verified:
the failure runbook's canary section documents the canary-run-count
dead-query mode, not the summary record), so the suite pins slo.md
alone plus a cross-doc guard that keeps the entry's grep-for-it
diagnostic true while the mode is unwired.

Standard-library ``unittest`` only; picked up through the
``test_*.py`` glob ``scripts/unittest_summary.sh`` runs for
``validate-formulae.yml``, whose daily scheduled run exercises this
file even on doc-only PRs the paths filter skips.
"""

import re
import unittest

from lib_wiring_doc_drift import invocation_lines, read_wiring_state, reflow_safe

# The wiring act: the step in alert-canary.yml must invoke the tested
# mode on a non-comment line. The non-comment line filter, the
# whitespace-flexible wording pins and the wiring-state read live in
# lib_wiring_doc_drift, shared with the patrol-liveness and
# weekly-stale suites (the byte-identical copies the jscpd ratchet,
# baseline 0, rejects).
_CANARY_SUMMARY_MODE_RE = re.compile(r"canary-summary\b")

# The pending pin, anchored to the Alert-canary health entry's own
# subject (the CANARY_SUMMARY record this entry is about) so a sibling
# entry's pending clause cannot satisfy or trip either branch.
SLO_PENDING_RE = reflow_safe(
    "no `CANARY_SUMMARY:` line appears in a canary run's log until an "
    "`if: always()` `canary-summary` step is added"
)

# The pre-wiring present-tense claim: the entry's own diagnostic says
# grep for the record and you find only the test suite. Once the step
# lands, that diagnostic is false as written, so the wiring PR must
# rewrite it in the same change.
SLO_GREP_ONLY_TESTSUITES_RE = reflow_safe(
    "grep for `CANARY_SUMMARY:` and you will find only the test suite"
)


class CanarySummaryWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = read_wiring_state(_CANARY_SUMMARY_MODE_RE)
        cls.slo_text = state["slo_text"]
        cls.canary_text = state["canary_text"]
        cls.wired = state["wired"]

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: either alert-canary.yml invokes the mode
        # on an executed line, or it does not. A rename of the mode
        # (canary-summary) must trip here rather than silently flipping
        # every other case to the "wired" branch through a failed
        # regex. A rename must update this file in the same PR.
        if not self.wired:
            self.assertEqual(
                invocation_lines(self.canary_text, _CANARY_SUMMARY_MODE_RE),
                [],
                "alert-canary.yml appears to reference canary-summary "
                "only in comments; if the mode was renamed, update the "
                "regex in "
                "scripts/test_canary_summary_wiring_doc_drift.py in "
                "the same PR",
            )

    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "alert-canary.yml invokes canary-summary but docs/slo.md "
                "still says no CANARY_SUMMARY line appears until an "
                "if: always() step is added; update the Alert-canary "
                "health entry to the live-record wording in the wiring "
                "PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "docs/slo.md's Alert-canary health entry does not state "
                "that no CANARY_SUMMARY line appears until an "
                "if: always() canary-summary step is added, while "
                "alert-canary.yml invokes no canary-summary mode; the "
                "record's contract is being documented as live "
                "coverage",
            )

    def test_slo_grep_diagnostic_matches_wiring_state(self):
        # The entry's own diagnostic for the unwired state ("grep for
        # CANARY_SUMMARY: and you will find only the test suite") is a
        # factual claim about the repository. While the mode is
        # unwired it must hold; once the step lands it is false as
        # written and must be rewritten in the same change.
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_GREP_ONLY_TESTSUITES_RE,
                "alert-canary.yml invokes canary-summary but docs/slo.md "
                "still tells the reader a grep for CANARY_SUMMARY finds "
                "only the test suite; the diagnostic is false as "
                "written once the step lands",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_GREP_ONLY_TESTSUITES_RE,
                "docs/slo.md's Alert-canary health entry no longer "
                "carries its grep-for-the-record diagnostic while "
                "alert-canary.yml invokes no canary-summary mode; the "
                "entry's verification path for the unwired state was "
                "dropped",
            )


if __name__ == "__main__":
    unittest.main()
