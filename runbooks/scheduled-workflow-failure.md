# Scheduled Workflow Failure Runbook

**Repository:** `kubestellar/homebrew-tap`
**Applies to:** `CodeQL Analysis`, `OpenSSF Scorecard`, `Fuzzing`, `Homebrew CI`, `Validate Formulae`, `Stale Issues`, `actionlint`, and the [`pull_request_target` `startup_failure` burst class](#incident-class-correlated-startup_failure-bursts-on-pull_request_target-workflows)

---

## When to Use This Runbook

Use this runbook when you are assigned, or notice, an auto-filed issue
titled `Workflow failure: <workflow name>` and labeled `workflow-failure`.
These issues are created by
[`.github/workflows/scheduled-workflow-failure-issue.yml`](../.github/workflows/scheduled-workflow-failure-issue.yml)
(applied in #441; extended to `actionlint` in
[#551](https://github.com/kubestellar/homebrew-tap/pull/551)) whenever:

- A scheduled (`cron`) or manually (`workflow_dispatch`) triggered run of
  `CodeQL Analysis`, `OpenSSF Scorecard`, `Fuzzing`, `Stale Issues`, or
  `actionlint` fails, or
- `Homebrew CI` or `Validate Formulae` fails on `main`.

This closes the alert gap described in [`docs/slo.md`](../docs/slo.md#slos-service-level-objectives):
previously these scheduled/`main` runs could fail silently, with detection
depending on someone noticing a red check.

The alert workflow itself is monitored by
[`alert-canary.yml`](../.github/workflows/alert-canary.yml) (daily): if
`scheduled-workflow-failure-issue.yml` has no run in the last 24h, it files
`Workflow failure: Open Issue on Scheduled Workflow Failure`. Check whether the
workflow was disabled (60 days of inactivity) or its trigger list was broken.

## Immediate Triage

1. Open the linked run from the auto-filed issue and read the failing step's
   logs.
2. Classify the failure:
   - **Infrastructure/transient** (runner outage, network timeout, upstream
     rate limit) — re-run the workflow (`gh run rerun <run-id> --repo
     kubestellar/homebrew-tap`) and comment the outcome on the issue.
   - **Known recurring signature** — check the
     [Known Recurring Failure Signatures](#known-recurring-failure-signatures)
     table below before investigating from scratch.
   - **Real regression** (formula syntax/structure break, dependency scan
     finding, drift check failure) — proceed to step 3.
3. For `Homebrew CI` / `Validate Formulae` failures on `main`, treat as a
   candidate incident per [`docs/slo.md`](../docs/slo.md) and follow the
   [Formula Rollback Runbook](formula-rollback.md) if user installs are
   affected.
4. For `CodeQL Analysis` / `OpenSSF Scorecard` failures, distinguish a scan
   *execution* failure (the job itself errored — fix the workflow/config)
   from a scan *finding* (a security alert was reported — triage under
   normal vulnerability handling, not this runbook).
5. For `Fuzzing` failures, check whether a recent `Formula/**` change or an
   unrelated shared-script change (e.g. to `scripts/validate_formulae.py`)
   caused the regression, then fix and re-run.
6. For `Stale Issues` failures, this is an infra/permissions/reusable-workflow
   break in the stale-triage automation itself (see
   [#365](https://github.com/kubestellar/homebrew-tap/issues/365)), not a
   formula or code regression — issues/PRs due for stale-marking or
   auto-closing per policy simply won't be, with no other signal until this
   alert fires. Fix the workflow/permissions issue and re-run.
7. For `actionlint` failures, this signals a floating-tag pin drift or a
   shellcheck regression in a workflow file with no matching
   `.github/workflows/**`/`scripts/**.sh` push or PR diff — fix the
   underlying lint finding or re-pin the action and re-run.
8. For a `workflow job-timeout gate: FAIL` banner from the
   `path filters cover invoked files` check (the `workflow-paths` job of
   `actionlint`, which runs `scripts/check_workflow_timeouts.py`): one or
   more normal jobs were added or edited without a `timeout-minutes:` cap,
   so they would run on GitHub's 360-minute default when they hang (the
   gap tracked in
   [#806](https://github.com/kubestellar/homebrew-tap/issues/806)). Add
   `timeout-minutes:` to each listed job: `5` matches every other short
   job in this tap (`actionlint.yml`, `alert-canary.yml`,
   `pr-verifier.yml`, `scheduled-workflow-failure-issue.yml`); match the
   job's real budget for longer ones (`brew-ci.yml`'s matrix job uses 30,
   `validate-formulae.yml`'s main job 10). A job whose body is a
   `uses:` call to a reusable workflow cannot take the key: cap it in
   the reusable workflow itself (`kubestellar/infra` for this tap), as
   the banner's guidance line says.

## Known Recurring Failure Signatures

These `Homebrew CI` failures have a confirmed root cause and a known outcome —
check here before re-investigating from scratch.

| Signature | Root cause | Expected outcome |
|-----------|------------|-------------------|
| `brew audit --strict` fails on exactly one formula with `` Stable: `version X.Y.Z` is redundant with version scanned from URL `` (no other finding) | `goreleaserbot`'s formula-bump commits always emit an explicit `version "X.Y.Z"` line. Homebrew's `redundant_version` strict-audit rule flags this whenever the tag is a plain semver (a stable release, e.g. `v0.9.15`) because the version is then also inferable from the download URL. It does **not** fire for nightly tags (e.g. `v0.9.15-nightly.20260920`), whose suffix isn't trivially URL-inferable — so this is specific to stable-version bump commits, confirmed recurring at [#426](https://github.com/kubestellar/homebrew-tap/issues/426) (`kc-agent` v0.3.41, 2026-09-13) and [#511](https://github.com/kubestellar/homebrew-tap/issues/511) (`kubestellar-deploy`, v0.9.15, 2026-09-20). | `brew audit --strict` is a lint, not an install check — `brew install`/`brew upgrade` are unaffected. In every observed case, main went green again within minutes once the next commit (usually a same-day nightly bump) superseded the flagged stable-version commit. **Confirm `main`'s current `Homebrew CI` run is green before closing** the auto-filed issue as resolved-by-supersession; do not treat it as a live incident once confirmed. The permanent fix (accepting a *sole* `redundant_version` finding as non-fatal in `scripts/brew_audit_all.sh`) landed in [#515](https://github.com/kubestellar/homebrew-tap/pull/515) (merged 2026-09-20) — the script now logs it as an `::warning::` and continues. If this signature re-appears on `main` after that date, look for a *regression* in the tolerance (e.g. an extra problem line alongside the redundant-version one, which is designed to still fail), not for an unfiled fix. |
| `Validate Formulae` → `unit tests + drift check` fails only `test_formula_test_block_readonly_invariants...test_test_block_chains_at_least_two_readonly_system_calls` for `kubestellar-deploy` and/or `kubestellar-ops` with `test do body has 1 read-only ... invocations, want at least 2` | Historically, `goreleaserbot`'s nightly formula-bump commits regenerated the whole `.rb` from a `brews[].test` template in [kubestellar-mcp `.goreleaser.yaml`](https://github.com/kubestellar/kubestellar-mcp/blob/main/.goreleaser.yaml) that only emitted `system bin/"<tool>", "version"`, wiping every in-tap re-add of the second `--help` call ([#532](https://github.com/kubestellar/homebrew-tap/pull/532), [#556](https://github.com/kubestellar/homebrew-tap/pull/556), [#564](https://github.com/kubestellar/homebrew-tap/pull/564), [#572](https://github.com/kubestellar/homebrew-tap/issues/572)). The upstream template was fixed in [kubestellar-mcp#1003](https://github.com/kubestellar/kubestellar-mcp/pull/1003) (merged 2026-09-26): the `brews[].test` block for both `kubestellar-ops` and `kubestellar-deploy` now chains `system bin/"<tool>", "version"` **and** `system bin/"<tool>", "--help"`. | Since the upstream fix, a fresh recurrence of this exact signature on `main` means the `brews[].test` block in `.goreleaser.yaml` regressed (either call dropped, or `goreleaserbot` is pushing from a pre-1003 branch) — verify [`.goreleaser.yaml`'s `brews:` section](https://github.com/kubestellar/kubestellar-mcp/blob/main/.goreleaser.yaml) still chains both calls before re-adding `--help` in the tap as a temporary patch, and do **not** weaken the invariant in `scripts/test_formula_test_block_readonly_invariants.py`. |

## Incident class: correlated `startup_failure` bursts on `pull_request_target` workflows

**Not covered by any alert in this repository.**
`scheduled-workflow-failure-issue.yml`'s job gate is
`conclusion == 'failure'` only, and its watch list contains none of the four
`pull_request_target`-triggered workflows (`pr-verifier.yml`, `greetings.yml`,
`ai-fix.yml`, `copilot-automation.yml`). A run that GitHub rejects before
creating any job concludes `startup_failure`, not `failure`, so even adding
the names to the watch list alone would not fire the alert.

### Observed instance (2026-12-04)

On 2026-12-04 at 06:43:51-06:43:54 UTC, all four `pull_request_target`
workflows failed `startup_failure` on the same PR event
([PR #807](https://github.com/kubestellar/homebrew-tap/pull/807), branch
`ci-maintainer/workflow-timeout-gate`, head `9edf96d`), followed by a fifth
run at 06:51:25Z (`PR Verifier` again, on the same head SHA — no new commit):

| Run | Workflow | Created | Event |
|-----|----------|---------|-------|
| [47283594037](https://github.com/kubestellar/homebrew-tap/actions/runs/47283594037) | PR Verifier | 06:43:51Z | `pull_request_target` |
| [47283595861](https://github.com/kubestellar/homebrew-tap/actions/runs/47283595861) | AI Fix with Copilot | 06:43:52Z | `pull_request_target` |
| [47283597546](https://github.com/kubestellar/homebrew-tap/actions/runs/47283597546) | Copilot PR Automation | 06:43:53Z | `pull_request_target` |
| [47283598837](https://github.com/kubestellar/homebrew-tap/actions/runs/47283598837) | Greetings | 06:43:54Z | `pull_request_target` |
| [47284591516](https://github.com/kubestellar/homebrew-tap/actions/runs/47284591516) | PR Verifier | 06:51:25Z | `pull_request_target` |

Signature (verified on every run): zero jobs
(`GET .../runs/<id>/jobs` returns `total_count: 0`), zero check runs for the
affected workflows, and 404 on the run-logs endpoint — a run rejected at
startup/parse time, not a step-level failure. In the same minute, every
`pull_request`-triggered workflow on the identical head SHA `9edf96d`
succeeded (`Homebrew CI`, `Validate Formulae`, `actionlint`,
`CodeQL Analysis`; `Copilot DCO` skipped by its guard), and PR #807's status
check rollup stayed green throughout.

### Why it is not a local defect

- The four workflow files are byte-identical between the failing head
  `9edf96d` and `main`: PR #807 touches only `scripts/`, and the last commit
  touching any of the four files is `bf2132a` (2026-11-10, #789), with green
  `pull_request_target` runs on 2026-11-30 and earlier the same day the burst
  was absent (this repository had **zero** `startup_failure` runs between
  2026-11-30 and 06:43:51Z on 2026-12-04).
- `greetings.yml`, `ai-fix.yml` and `copilot-automation.yml` call
  `kubestellar/infra` reusable workflows pinned to immutable SHA `220beeeb`;
  that commit still resolves and still contains all three `reusable-*.yml`
  files with `workflow_call:` triggers (verified 2026-12-04). `pr-verifier.yml`
  calls no reusable workflow at all (self-contained since #463), and it failed
  identically — which rules out any shared-pin theory by itself.
- The burst was **same-minute correlated across sibling repositories**:
  `kubestellar/console` was failing `Hold Issue Guard` and `Bug Fix Forensics`
  at 06:44:29-06:45:17Z and again at 06:51:17-06:52:16Z (bracketing both
  homebrew-tap bursts to the minute), and the same class was hitting
  `kubestellar/docs` (from 02:54:37Z, still recurring at 08:16:42Z),
  `kubestellar/console-marketplace` (04:12:39Z), `kubestellar/kubestellar-mcp`
  and `kubestellar/console-kb` through 07:43Z — including self-contained
  workflows with no `kubestellar/infra` pin in every one of them.
- Conclusion: a transient external condition on GitHub's privileged
  (`pull_request_target`) dispatch path, not a repository regression. The
  repo-local `startup_failure` classes this tap has hit before (the broken
  reusable-workflow reference fixed in #463, the inlined-greetings failure
  fixed in #160) were *permanent* (every run until fixed) and *repo-unique*
  (no sibling showed the same signature at the same time).

### Detecting it manually

```bash
gh api "repos/kubestellar/homebrew-tap/actions/runs?status=startup_failure&per_page=50" \
  --jq '.workflow_runs[] | [.id, .name, .event, .created_at, .head_branch] | @tsv'
```

Corroborate against siblings before assuming a repo-local cause (any sibling
failing the same way in the same window indicates the external/transient
class; on 2026-12-04 every other `kubestellar/*` repo that runs
`pull_request_target` workflows was hit in the same window):

```bash
for repo in console console-kb console-marketplace docs kubestellar-mcp; do
  gh api "repos/kubestellar/$repo/actions/runs?status=startup_failure&per_page=50" \
    --jq '.workflow_runs[] | select(.event=="pull_request_target") |
          [.name, .created_at] | @tsv' | sed "s/^/$repo /"
done
```

### Impact assessment

- **Merge safety: none.** Both required status checks (`brew-ci gate`,
  `unit tests + drift check`, per
  [`.github/branch-protection-policy.md`](../.github/branch-protection-policy.md))
  run on the `pull_request` event and were green on the affected head SHA. No
  merge-gating check depends on a `pull_request_target` workflow; `PR
  Verifier`'s `Verify PR Title` check is advisory (not in the required
  contexts list).
- **What is actually lost during a burst:** the PR-title lint convenience, the
  greeting comment on new PRs, and the Copilot PR-automation/ai-fix
  conveniences. All re-run on the next matching PR event after the transient
  condition clears; a missed `Verify PR Title` check can be reproduced
  locally with `PR_TITLE='<title>' scripts/verify_pr_title.sh` and is enforced
  again on the next push to the PR branch.

### Response

1. Verify the burst signature (zero jobs, zero check runs, 404 logs) with the
   command above, and check siblings for the same-window correlation.
2. Do **not** change any `.github/workflows/` file in response to a burst
   correlated across sibling repositories: the byte-identical-file evidence
   above means there is nothing repo-local to fix, and repin/reguard churn
   adds real risk against a transient. The repo-local `startup_failure`
   classes this tap has hit before (#160, #463) were permanent and
   repo-unique; duration alone does not change the classification — the
   2026-12-04 window ran over five hours across the org and cleared with no
   repository change anywhere.
3. Watch the next `pull_request`/`pull_request_target` events on a new PR in
   this repo. If the same workflow names fail `startup_failure` on a *later,
   different* PR while `pull_request`-triggered workflows stay green, **and
   siblings are clean at that time**, escalate as repo-local and re-triage
   from the #160/#463 playbook (check that every `uses:` pin resolves and the
   caller file parses). The sibling check is the discriminator:
   same-window correlation across repos means external; a repo failing alone
   means repo-local.
4. If bursts recur at a rate that materially delays PR processing (e.g. the
   PR-title check never running on new PRs), file an issue proposing a
   `startup_failure` arm for `scheduled-workflow-failure-issue.yml` — the
   watch list would also need the `pull_request_target` workflow names
   added, and both edits live under `.github/workflows/`, which this lane's
   token cannot push; a maintainer or a workflows-capable lane must land
   them.

## Closing the Loop

- Fix the underlying cause and confirm the workflow passes on `main` (or via
  `workflow_dispatch`).
- **Do not close** the auto-filed issue until that passing run is confirmed —
  the workflow does not auto-close issues; a maintainer must close it once
  green.
- If the same workflow keeps failing repeatedly for unrelated causes,
  consider whether the workflow itself needs to be fixed or split, and file a
  tracking issue for that separately.

## Notes

- The alert workflow only fires for `schedule`/`workflow_dispatch` events (for
  `CodeQL Analysis`, `OpenSSF Scorecard`, `Fuzzing`, `Stale Issues`,
  `actionlint`) or `main`-branch runs (for `Homebrew CI`, `Validate Formulae`)
  — pull-request failures are already visible via the PR's own status checks
  and do not need a duplicate issue. The one exception is the
  [`pull_request_target` `startup_failure` burst
  class](#incident-class-correlated-startup_failure-bursts-on-pull_request_target-workflows)
  above: those runs produce no check run at all, so neither the PR's status
  rollup nor the alert workflow shows them.
- No runtime backend or metrics exporter is added by this mechanism; it is a
  GitHub Actions `workflow_run` → `gh issue create`/`comment` job only, per the
  no-backend-configured scope of this repository (see `docs/slo.md`).
