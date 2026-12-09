## What changed

- `docs/slo.md` and `runbooks/scheduled-workflow-failure.md`: the two
  PR-filter-parity entries and the push-concurrency entry that cite
  #869 as the wiring's folded spec tracker now state that #869 closed
  as complete, and name #870 (script half) and #883 (the wiring
  itself) as where each half landed. The read of the old wording -
  "wired per the spec folded into #869" - is that #869 is an open
  tracker holding a pending spec, which has been false since
  2026-12-07T02:27:15Z, when the merge of #870 closed it while the
  parity wiring spec folded into it was still two PRs from landing.
- `scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py`:
  the `test_docs_name_the_tracker` pin's comment and failure message
  now describe #869 as the closed record of the wiring rather than
  "the spec for the pending step", matching the docs it asserts
  against.

## Why

Issue #869 closed on 2026-12-07 at the merge of PR #870 (its
scorecard-concurrency subject) while still carrying three folded
`docs/slo.md`-component findings, one of which (the PR-filter-parity
wiring) landed only at 06:22:14Z the same day in PR #883. The wiring
doc-drift suite keeps both documents honest about the wiring state in
both directions, but its tracker pin only required the string
`issues/869` to appear, not that the issue be open, so the docs could
cite a closed issue as the holder of a pending spec without any gate
noticing. The suite stays green and the docs stayed misleading in the
same breath: the exact drift-shape this repository's drift suites
exist to catch, in the document incident responders read mid-burst.
The rewording makes the citation self-describing (closed record,
landed-in pointers), so a reader no longer needs the issue list to
know whether to expect pending work behind the link.
