#!/usr/bin/env python3
r"""Drift tests pinning the patrol-liveness coverage claim to
``alert-canary.yml``'s actual wiring state.

PR #872 landed the tested script half of #837 (the
``patrol-canary-run-count`` / ``patrol-canary-body`` modes of
``scripts/workflow_failure_notify.sh``) together with doc lines that
stated the coverage in the present tense, "is covered by the canary's
patrol-liveness half" in ``docs/slo.md`` and "The canary covers the
patrol's own liveness too" in the failure runbook, while the workflow
step that would provide that coverage did not exist:
``alert-canary.yml`` still called only ``canary-run-count``,
``check-existing-issue`` and ``canary-body``, and #837 remained parked
at ``stage/045-needs-decision`` on the remediation shape. An operator
auditing alert coverage from the docs would conclude a dead patrol
files an alarm when it does not. That is the exact reading that costs the most
during a recurrence of the burst class, when the patrol's window math
(slo.md: a 26-hour lookback measured from run time) silently drops the
patrol-less day's runs from every future window.

The same document already carries the convention for this state: its
``PATROL_SUMMARY`` and ``CANARY_SUMMARY`` entries both say "The mode is
not yet invoked by any workflow" while their wiring steps stay pending
(#855 for the patrol record, and the canary-summary step whose
contract the slo.md Alert-canary health entry documents; the
canary-summary half is pinned by its own suite,
``scripts/test_canary_summary_wiring_doc_drift.py``, per #901 - an
earlier revision of this comment cited #839 as that wiring's tracker,
but #839 is the closed nightly-clobber postmortem, not a wiring
tracker). These tests hold the patrol-liveness entry to that
convention, in both directions:

- while the workflow lacks a patrol-liveness step, both docs must say
  the step is **not yet** wired (present-tense coverage claims fail);
- once a step that resolves ``patrol-canary-run-count`` exists in
  ``alert-canary.yml``, the not-yet wording must be removed (a landed
  step described as unwired is the same drift, mirrored).

Detection is deliberately on the wiring act the step must perform,
invoking ``patrol-canary-run-count``, not on step names or env-var
names, so a wiring PR that renames the step or binds ``PATROL_FILE``
differently still flips the state as long as it calls the tested mode.
The non-comment line filter, the whitespace-flexible wording pins and
the wiring-state read live in ``scripts/lib_wiring_doc_drift.py``,
shared with the weekly-stale and PR-filter-parity suites: two of those
three grew byte-identical copies of the helpers, which the jscpd
ratchet (baseline 0) rejects.

Standard-library ``unittest`` only, matching
``scripts/test_patrol_fix_verification_doc_drift.py``;
``validate-formulae.yml`` picks the file up through
``scripts/unittest_summary.sh``'s ``test_*.py`` glob, and the daily
scheduled run exercises it even on doc-only PRs the paths filter
skips.
"""

import re
import unittest

from lib_wiring_doc_drift import invocation_lines, read_wiring_state, reflow_safe

# The wiring act: the step in alert-canary.yml must invoke the tested
# mode. Matching the mode name as a word inside the workflow text finds
# it wherever it appears (a run: block, an env expansion, a comment is
# NOT enough on its own; see _workflow_invokes_patrol_canary_mode,
# which requires it inside the executed body, not the prose). The
# non-comment filter, the doc-wording pins and the wiring-state read
# come from lib_wiring_doc_drift, shared with the weekly-stale and
# PR-filter-parity suites (the byte-identical copies the jscpd
# ratchet, baseline 0, rejects).
_PATROL_CANARY_MODE_RE = re.compile(r"patrol-canary-run-count")

# Both pending pins are anchored to the patrol-liveness entry's own
# subject on BOTH sides of the wiring flip (#892, the #884 class):
# docs/slo.md and the runbook carry several near-identical "not yet
# invoked/wired" clauses whose own steps stay genuinely unwired
# (CANARY_SUMMARY, weekly-stale), and an un-anchored
# wired-branch assertNotRegex scans the whole document, so the day
# this entry flips a sibling entry's correct pending clause fails the
# suite on a doc that is right. The parity suite false-positived on
# exactly that shape the day its wiring landed (#884, fixed by #891).
# Each pin must pair the clause with this entry's own subject: the
# SLO pin with the alert-canary workflow this entry is about, the
# runbook pin with the alert-canary.yml it names, so a sibling
# entry's clause cannot satisfy or trip either branch.
SLO_PENDING_RE = reflow_safe(
    "The step is not yet invoked by any workflow**: `alert-canary.yml`"
)
RUNBOOK_PENDING_RE = reflow_safe(
    "the step is not yet wired into `alert-canary.yml`**, which still calls"
)

# The pre-#872-fix present-tense claims, whose reappearance while the
# step is unwired is the exact drift these tests exist to catch.
SLO_LIVE_CLAIM_RE = reflow_safe("is covered by the canary's patrol-liveness half")
RUNBOOK_LIVE_CLAIM_RE = reflow_safe("The canary covers the patrol's own liveness too")


class PatrolCanaryWiringDocDriftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        state = read_wiring_state(_PATROL_CANARY_MODE_RE)
        cls.slo_text = state["slo_text"]
        cls.runbook_text = state["runbook_text"]
        cls.canary_text = state["canary_text"]
        cls.wired = state["wired"]

    def test_wiring_state_is_decided_not_assumed(self):
        # The detector itself: either alert-canary.yml invokes the mode
        # on an executed line, or it does not. This assertion exists so
        # a refactor of the mode name (renaming
        # patrol-canary-run-count) trips here rather than silently
        # flipping every other case to the "wired" branch through a
        # failed regex. A rename must update this file in the same PR.
        if not self.wired:
            self.assertEqual(
                invocation_lines(self.canary_text, _PATROL_CANARY_MODE_RE),
                [],
                "alert-canary.yml appears to reference "
                "patrol-canary-run-count only in comments; if the mode "
                "was renamed, update the regex in "
                "scripts/test_patrol_canary_wiring_doc_drift.py in the "
                "same PR",
            )

    def test_slo_doc_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "alert-canary.yml invokes patrol-canary-run-count but "
                "docs/slo.md still says the step is not yet invoked by "
                "any workflow; update the patrol-liveness entry to the "
                "live-coverage wording in the wiring PR",
            )
        else:
            self.assertRegex(
                self.slo_text,
                SLO_PENDING_RE,
                "docs/slo.md's patrol-liveness entry does not state that "
                "the step is not yet invoked by any workflow, while "
                "alert-canary.yml calls no patrol-canary mode; the "
                "script modes' contract is being documented as live "
                "coverage (regression of the #872 doc drift)",
            )

    def test_runbook_matches_wiring_state(self):
        if self.wired:
            self.assertNotRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "alert-canary.yml invokes patrol-canary-run-count but "
                "the runbook still says the step is not yet wired; "
                "update the canary section in the wiring PR",
            )
        else:
            self.assertRegex(
                self.runbook_text,
                RUNBOOK_PENDING_RE,
                "the failure runbook's canary section does not state "
                "that the step is not yet wired into alert-canary.yml, "
                "while the workflow calls no patrol-canary mode; the "
                "section is teaching live coverage that does not exist "
                "(regression of the #872 doc drift)",
            )

    def test_slo_doc_present_tense_claim_absent_while_unwired(self):
        # The strongest form of the drift: the exact present-tense
        # sentence #872 shipped, which reads as live coverage. While
        # the step is unwired it must not reappear; once wired, this
        # test holds no opinion (the live wording is free to return).
        if self.wired:
            self.skipTest("patrol-liveness step is wired; live wording allowed")
        self.assertNotRegex(
            self.slo_text,
            SLO_LIVE_CLAIM_RE,
            "docs/slo.md states the patrol's liveness 'is covered by the "
            "canary's patrol-liveness half' while alert-canary.yml "
            "invokes no patrol-canary mode; the coverage claim is "
            "false as written (the #872 doc drift)",
        )

    def test_runbook_present_tense_claim_absent_while_unwired(self):
        if self.wired:
            self.skipTest("patrol-liveness step is wired; live wording allowed")
        self.assertNotRegex(
            self.runbook_text,
            RUNBOOK_LIVE_CLAIM_RE,
            "the failure runbook states 'The canary covers the patrol's "
            "own liveness too' while alert-canary.yml invokes no "
            "patrol-canary mode; the canary section teaches a check "
            "that does not run (the #872 doc drift)",
        )

    def test_docs_name_the_tracker(self):
        # Both docs must keep pointing at #837 as the wiring tracker
        # while it is open, in either state, so a reader who needs the
        # step has the spec.
        for name, text in (("docs/slo.md", self.slo_text), ("runbook", self.runbook_text)):
            with self.subTest(doc=name):
                self.assertIn(
                    "issues/837",
                    text,
                    f"{name} no longer links #837; the patrol-liveness "
                    "wiring tracker is the spec for the pending step",
                )


if __name__ == "__main__":
    unittest.main()
