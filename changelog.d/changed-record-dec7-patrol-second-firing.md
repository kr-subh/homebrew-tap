## What changed

- `runbooks/scheduled-workflow-failure.md` gained a "The burst's
  second day, and the patrol's second firing (2026-12-07 record)"
  subsection recording the patrol's second live detection: run
  47779961955 (2026-12-07 08:24 UTC, success) found 92 in-window
  runs across 17 branches and, finding no open tracker (the Dec-6
  one, #867, was closed completed at 06:11:38Z), auto-filed #890 as
  a fresh burst tracker.
- `scripts/test_patrol_first_run_recurrence_doc_drift.py` pins the
  new record (heading, run id, issue, run count, branch count) so
  the patrol's firing history cannot silently regress to a
  single-day framing.

## Why

The 2026-12-06 recurrence record ends at the patrol's first firing
(#867). The burst ran on, and the patrol fired again the next day on
a window the record does not mention; a reader re-verifying the
runbook against the Actions API finds 92 in-class runs (51 from Dec
6, 41 from Dec 7 through 07:50:59Z, the four dependabot bumps among
them) the record is silent about, and cannot tell whether the patrol
detected the second day at all. The firing is also the patrol's
first fresh-tracker filing (its first firing commented on the then-
open #867), so the record now shows both halves of the dedup design
working: comment when a tracker is open, file when none is. The
classification is unchanged (external, sibling-correlated; zero
`pull_request_target` successes in this repository since 2026-11-30,
workflow files unchanged since `bf2132a`), so the response ladder's
no-workflow-churn step still applies.
