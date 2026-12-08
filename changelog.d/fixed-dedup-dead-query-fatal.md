## What changed

- `scripts/workflow_failure_notify.sh`'s `check-existing-issue` mode
  makes a failed `gh issue list` query fatal: exit 1 with a diagnostic
  on stderr (`gh issue list failed for repo=… workflow=…`), never an
  `exists=false` line. gh's stderr is captured to a scratch file and
  passed through on success (a successful query that warns on stderr
  can no longer pollute the `issue_number` line), and `GH` is honoured
  so tests can stub the binary — the same `GH` override the
  canary-run-count/patrol-canary-run-count/weekly-stale modes already
  accept.
- `scripts/test_workflow_failure_notify_check_existing.sh`: two new
  cases. Case 6 (dead query) pins exit 1, the diagnostic, and the
  absence of any `exists=`/`issue_number` line on stdout; case 7
  (warned-but-successful query) pins the stream separation — stdout
  stays exactly the two-line `$GITHUB_OUTPUT` contract while the
  warning stays visible on stderr. Red-first verified: case 6's three
  assertions fail against the pristine mode (it printed `exists=false`
  and exited 0).
- `runbooks/scheduled-workflow-failure.md`: a triage paragraph for the
  new failure mode — a red alert/patrol/canary run whose
  `Check for existing open issue` step log says `gh issue list failed`
  is the dead dedup query, nothing was filed by that run, and the
  response is to re-run once the `gh` failure clears and check the
  open tracker before re-filing.

## Why

The dedup mode is shared by three workflows
(`scheduled-workflow-failure-issue.yml`, `startup-failure-patrol.yml`,
`alert-canary.yml`), and it was the one query mode in the script
without a failed-query-is-fatal policy: `canary-run-count`,
`patrol-canary-run-count`, `weekly-stale` and the patrol's `list-runs`
all exit 1 on a dead query, but `check-existing-issue` handed gh's
failure to the empty-`$existing` branch — `exists=false`, exit 0. Every
calling workflow reads that as "no open issue", so a transient `gh`
failure (rate limit, API outage, expired token) makes the alert
workflow and the patrol each file a duplicate tracker for a burst an
open tracker is already tracking, and the canary open a second
workflow-failure issue for an alarm it already filed. Duplicate
trackers have a real cost here: the patrol comments on the issue its
dedup finds, so a duplicate filing splits one burst's timeline across
two issues, and the 2026-12-07 close audit (#897) already had to chase
which tracker carried which evidence. A dead query that reads as "no
open issue" also inverts the runbook's dedup guarantee at exactly the
moment (an API outage) when several watched workflows are likely to
fail together.
