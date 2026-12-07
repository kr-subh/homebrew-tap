## What changed

- `scripts/workflow_failure_notify.sh`'s `canary-run-count` and
  `patrol-canary-run-count` modes pass their lookback window
  server-side (`gh run list --created >=<ISO>`, the Actions runs API's
  `created=` parameter) in addition to the existing client-side jq
  window filter, so the counted 100-run page is bounded to the window
  by the API. Both filters state the same boundary timestamp.
- `scripts/test_workflow_failure_notify_run_count.sh` and
  `scripts/test_workflow_failure_notify_patrol_canary.sh` pin the new
  argv shape: the `--created` flag, its UTC-ISO value shape, and the
  equality of the `--created` boundary with the jq filter's boundary.
- `docs/slo.md` (CANARY_SUMMARY entry) and
  `runbooks/scheduled-workflow-failure.md` (canary section) state the
  count as a window count and teach the page-ceiling reading for older
  run logs.

## Why

The count's page (`--limit 100`) was spent on the newest runs of any
age, with the window applied client-side afterwards — the exact
#846 page-ceiling defect class the patrol's `list-runs` fixed first.
On 2026-12-07 the watched alert workflow produced 182 runs in 24h
(every completed run of a watched workflow spawns one alert-workflow
run), and the canary's `Alert workflow runs since …` echo read `100`:
a page ceiling, indistinguishable from a day with exactly 100 runs.
The `-gt 0` alarm decision was never wrong (a ceiling still exceeds
zero), but the same count is what the future `CANARY_SUMMARY` record
will report and what the runbook teaches as the canary's measured
window, so the class is closed at the query before the record
inherits it.
