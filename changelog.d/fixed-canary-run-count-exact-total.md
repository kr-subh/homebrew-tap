## What changed

- `scripts/workflow_failure_notify.sh`'s `canary-run-count` and
  `patrol-canary-run-count` modes read the exact in-window run count
  from the Actions API's server-computed `total_count` field
  (`gh api repos/<repo>/actions/workflows/<file>/runs?created=<ISO>..*&per_page=1`)
  instead of counting the runs `gh run list --limit 100` happens to
  fetch. The failed-query-is-fatal contract, the single
  `run_count=<N>` stdout line, and the stderr passthrough for gh
  warnings are unchanged.
- `scripts/test_workflow_failure_notify_run_count.sh` and
  `scripts/test_workflow_failure_notify_patrol_canary.sh`: the argv
  pins move to the `gh api` shape (workflow-scoped endpoint,
  `created=<ISO>..*` range, `per_page=1`, `.total_count` projection),
  and each gains the red-first Case 1c: a window holding 150 runs must
  print `run_count=150`, which the page-counting mode cannot produce.
  `scripts/test_workflow_failure_notify_canary_summary.sh`'s no-leak
  stub follows the new invocation shape.
- `docs/slo.md` (CANARY_SUMMARY entry) and
  `runbooks/scheduled-workflow-failure.md` (canary section): the count
  is stated as the API's exact window total, with both prior page-
  ceiling states recorded (the pre-#899 any-age page and #899's
  window-bounded page that still reported `min(runs_in_window, 100)`).

## Why

Bounding the fetched page to the window server-side (#899) made the
page a window page, but counting a page can only ever produce a page
count: `--limit 100` plus a jq `length` reports
`min(runs_in_window, 100)`. Verified live on 2026-12-08, the mode
printed exactly `run_count=100` while the same window's Actions-API
`total_count` was 116+ (every completed run of a watched workflow
spawns one alert-workflow run, and the burst class makes watched-workflow
completions frequent). The runbook and the pending CANARY_SUMMARY
record's spec both teach that number as the canary's measured window,
so the count is read from the API's own total, which is exact with no
pagination loop and no client-side window filter to keep in agreement
with the server boundary. The alarm decision (`-gt 0`) was never wrong
under either prior state; only the reported number was.
