## What changed

- `scripts/test_check_workflow_paths_pr_parity_wiring_doc_drift.py`
  anchored the wired-branch pins to the parity entry's own subject
  (`actionlint.yml`'s `workflow-paths` job) on both sides of the
  wiring flip, instead of the generic "The mode is not yet invoked by
  any workflow" wording. The unwired branch already had this anchor;
  the wired branch did not.

## Why

The day the parity wiring landed (#883), the daily scheduled
`Validate Formulae` run failed: the wired-branch `assertNotRegex`
matched the CANARY_SUMMARY entry's pending clause in `docs/slo.md`
(line 368), wording that is correct while the `canary-summary` step
of `alert-canary.yml` is still genuinely unwired (#837). The parity
bullet itself had flipped correctly; the suite false-positived on a
sibling entry five headings away. The runbook pin had the same latent
shape against the patrol-canary section's "not yet wired" phrase, so
both pins are now subject-anchored in both directions (#884).
