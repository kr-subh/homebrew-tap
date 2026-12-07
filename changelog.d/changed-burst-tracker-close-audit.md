## What changed

- `runbooks/scheduled-workflow-failure.md`'s Closing the Loop section
  widened the closing-keyword ban from "the fix PR's body or commits"
  to ANY PR kind (fix, record, or docs), and recorded the 2026-12-07
  morning that forced the widening: three premature closes of live
  burst trackers in one morning (#879's `Fixes #867` at 02:07:14Z, a
  direct close of #867 at 06:11:38Z with no all-clear comment, and
  #893's `Closes #890` at 11:23:15Z with 83 in-class runs in the
  window and the newest four minutes old).
- `scripts/check_burst_tracker_closes.py` (new): the close-event
  observer the contract was missing. A closed burst-tracking issue is
  compliant only when its own timeline carries the patrol's
  clean-window all-clear comment; a close without one is reported as
  a contract violation with the evidence, whatever closed it. Pure
  classification runs in CI on fixtures; the live `--audit <owner/name>`
  mode reads the real tracker timelines via read-only `gh api` calls
  and reports (verified live: it flags both #867 and #890).
- `scripts/test_check_burst_tracker_closes.py` (new): 10 assertions
  over the classification logic (red-first verified: neutralizing the
  all-clear check fails 6), including the pins that the audit's title
  key matches the patrol workflow's filing TITLE and that prose
  discussing a clean window does not satisfy the contract.
- `scripts/test_patrol_fix_verification_doc_drift.py`: four new pins
  keep the widened rule, its two new instances, and the audit-script
  pointer from being quietly narrowed away; the rule-1 pin follows
  the widened phrasing.

## Why

The close condition ("the burst clears AND a patrol window reports a
clean pass") had a detector for its second half (the clean-window
step) but nothing observed the close event itself, so the contract was
honor-system. On 2026-12-07 it failed three times in one morning while
the burst was verifiably live; every premature close forces the patrol
to file a fresh tracker rather than comment on the existing one, and
the all-clear the closed issue was waiting for lands on a dead
timeline (#867 closed 06:11:38Z, re-filed as #890 at 08:24:03Z by the
same patrol). The live audit's wiring into the patrol workflow (failing
the job on a live violation) is specified in the runbook for a
workflows-capable lane, the same hand-off shape the parity gate used.
