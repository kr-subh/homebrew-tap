## What changed

- `runbooks/scheduled-workflow-failure.md` gained a "The burst's
  third day, and the patrol's third firing (2026-12-08 record)"
  subsection recording the patrol's third consecutive daily
  detection: run 48018710200 (2026-12-08 08:21 UTC, success) found
  66 in-window runs across 15 branches (42 on 2026-12-07 through
  16:28:58Z, 24 on 2026-12-08 through 04:54:17Z; PR Verifier 20,
  Copilot PR Automation 16, Greetings 15, AI Fix with Copilot 15)
  and, finding no open tracker, auto-filed #906 as a fresh burst
  tracker - and records *why* none was open: record PR #893's
  `Closes #890` keyword had closed the Dec-7 tracker at
  2026-12-07T11:23:15Z while the burst was verifiably live, the
  second premature close the closing-keyword ban predicts, flagged
  as a contract violation by
  `scripts/check_burst_tracker_closes.py --audit`.
- The Closing the Loop widening bullet now carries the receipt for
  its predicted cost: #893's keyword close forced the patrol's next
  firing to file #906 as a third fresh issue instead of continuing
  #890's timeline with a dated comment, so the per-day count record
  is split across three issues (#867, #890, #906).
- `scripts/test_patrol_first_run_recurrence_doc_drift.py` pins the
  new record (heading, run id, issue, run count, branch count, the
  premature-close causal chain, the zero-success streak's dated
  anchor, and the Closing the Loop receipt) so the firing history
  cannot silently regress to a two-day framing.

## Why

The 2026-12-07 record ends at the patrol's second firing (#890).
The burst ran into a third day, the patrol fired again on a window
the record does not mention, and the reason this firing *filed*
rather than commented is itself an operational event worth
recording: the prior tracker had been keyword-closed by the record
PR that documented it, which is exactly the close kind the Closing
the Loop section banned two days earlier. A reader re-verifying the
runbook against the Actions API finds 66 in-class runs and a third
open tracker the record is silent about, and cannot tell whether
the patrol detected the third day or why the count record forked.
The classification was re-derived per the ladder, not inherited
(zero-jobs signature on the newest window run; sibling-correlated
across all five siblings in the same window; at ~18:00Z the burst
still 100% in-class org-wide with every `pull_request_target` run
of the day in all six repositories concluding `startup_failure`),
so the response ladder's no-workflow-churn step still applies.
