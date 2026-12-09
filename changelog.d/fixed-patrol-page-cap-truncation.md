## What changed

- `scripts/startup_failure_patrol.sh` `list-runs` can no longer
  report a page cap as a window: the 10-page pagination walk now
  reads the Actions API's server-computed `total_count` for the same
  lookback window (the same field `workflow_failure_notify.sh
  canary-run-count` reads) and exits 1 — with a diagnostic naming the
  API's window total, the fetched total and the remedy — when the
  window holds more raw `startup_failure` runs than the cap fetched.
  A capped walk whose API response carried no `total_count` fails the
  same way (unverified, never assumed complete). Before this, a
  window of 1000+ raw runs stopped at the cap with exit 0 and no
  marker anywhere, so the workflow's `run_count`, the burst body's
  counts and the `PATROL_SUMMARY` record all carried the cap as if it
  were the window, dropping the oldest runs that establish burst
  duration.
- The `--jq` projection emits a `# window_total <n>` marker line
  (stripped from stdout like the existing `# page_runs` marker), so
  the cross-check needs no extra API call.
- `scripts/test_startup_failure_patrol.sh` gains five new case
  groups (capped-and-truncated fails with both totals, capped-and-
  complete stays exit 0, capped-without-total_count fails as
  unverified, the markers never reach stdout, and the capped pages'
  argv keeps the `created=`/`status=`/`per_page=` query shape the
  total describes). Red-first verified: 9 assertions fail against
  the pristine script.
- `runbooks/scheduled-workflow-failure.md` documents the new red-run
  mode (`page cap truncated the window`) beside the canary's
  dead-query paragraph, and `docs/slo.md`'s Burst-patrol health entry
  records that a capped window now surfaces as `query_error`/run_count
  `unknown` in the `PATROL_SUMMARY` record rather than as a burst
  with a silently short count.

## Why

The patrol is the only detector for the `pull_request_target`
`startup_failure` burst class, and its window count is the number the
burst-tracking issue, the runbook's incident records and the SLO
records all teach. #846 fixed the one-page ceiling (107-run burst);
#899 and #903 closed the same class for the canary's count; the
10-page cap was the remaining tier, silent by construction: the stop
condition (`page_runs < per_page`) is exactly what does not hold when
the cap ends the walk, and nothing compared the fetched total with
the window the API itself counted. The org-wide burst class scales
with PR traffic (141 raw runs in 48h at the time of the fix), so a
1000+ run window is the big-day case the cap exists for, and it is
the day the patrol's counts matter most.
