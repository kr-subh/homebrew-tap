## What changed

- `scripts/test_patrol_canary_wiring_doc_drift.py` and
  `scripts/test_weekly_stale_wiring_doc_drift.py` anchored all four
  pending-wording pins (two per suite) to their own entry's subject on
  BOTH sides of the wiring flip, instead of the generic "not yet
  invoked/wired by any workflow" wording that each suite's regex
  scanned the whole document for.

## Why

The #884 class, one step earlier: the parity suite false-positived on
the daily scheduled `Validate Formulae` run the day its wiring landed
(fixed for parity only by #891), because its wired-branch
`assertNotRegex` matched the CANARY_SUMMARY entry's correct pending
clause five headings away. The patrol-canary and weekly-stale suites
carried the identical un-anchored shape: the day `alert-canary.yml`
gains the patrol-liveness or weekly-liveness step, their wired-branch
assertions would scan the whole of `docs/slo.md` and the runbook and
fail on whichever sibling entry's clause is still genuinely pending.
Today each phrase is unique in its document, so nothing is red now;
the failure fires on the first future entry that reuses the generic
wording, exactly as it did for parity (#892).
