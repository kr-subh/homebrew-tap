## What changed

- `scripts/check_workflow_paths.py --pr-filter-parity` (the mode #866
  shipped fully tested but unwired) now runs as a step of the
  `workflow-paths` job in `actionlint.yml`, as a sibling of the
  path-filter, job-timeout, action-pin and push-concurrency gates. That
  job's own `paths:` filter covers `.github/workflows/**`, so the next
  one-sided edit of a `on.push.paths` list or a `dorny/paths-filter`
  block (the #722/#731/#830 drift shape) fails on the PR that
  introduces it, with a `workflow PR-filter parity gate: FAIL` banner -
  previously the only live catch for a workflow-file-only PR was the
  daily scheduled run or a local invocation.
- `docs/slo.md`'s Workflow-lint health bullet and the failure runbook's
  triage step 10 drop the "not yet invoked by any workflow" /
  "not yet wired" pending clauses and restate the coverage as live,
  the flip-path `scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py`
  was built to force; both docs keep linking #869, the folded spec
  tracker, as its `test_docs_name_the_tracker` requires in either
  wiring state.

## Why

The gate's only wired invocation (`test_repo_workflows_pass_parity_today`
inside `validate-formulae.yml`'s unit-test arm) is gated by that
workflow's dorny paths-filter, which does not match a workflow-file-only
PR - the exact PR shape that produces the parity drift - so until this
step landed, drift on that shape was invisible at review time. The
wiring was spec'd verbatim in #869 and handed to the workflows-capable
lane (folded into #880's tracker comment) because the quality lane's
token cannot push `.github/workflows/**`.

Refs #869 (wiring half; the script half landed in #866).
