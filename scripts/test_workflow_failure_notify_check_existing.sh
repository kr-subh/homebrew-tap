#!/usr/bin/env bash
# test_workflow_failure_notify_check_existing.sh — regression tests for
# the `check-existing-issue` mode of scripts/workflow_failure_notify.sh.
#
# Guards the extracted-from-inline-bash contract for the "Check for
# existing open issue" step in
# .github/workflows/scheduled-workflow-failure-issue.yml (and the same
# dedup step in startup-failure-patrol.yml and alert-canary.yml), which
# (unlike the comment-body/issue-body/failed-jobs steps in the alert
# workflow) previously inlined its `gh issue list … --jq …` dedup
# snippet untested:
#
#   1. the mode calls `gh issue list --repo <REPOSITORY> --state open
#      --label workflow-failure --search 'in:title "..."' --json
#      number,title --jq '...'` — arguments must land in that exact
#      shape, so a future edit that drops --label or --state is caught
#      here (dropping either would widen the dedup search and risk
#      matching a closed or unrelated issue);
#   2. an exact title match prints `exists=true` followed by
#      `issue_number=<N>` on stdout, matching the workflow's
#      `$GITHUB_OUTPUT` contract;
#   3. no match prints only `exists=false`;
#   4. the `--search` term is built from the exact workflow name (so a
#      future edit cannot widen it and risk a false-positive dedup);
#   5. missing REPOSITORY or WORKFLOW_NAME fails fast with exit 1 and a
#      "missing required env var" message;
#   6. a FAILED `gh issue list` query exits 1 with a diagnostic on
#      stderr and prints NO `exists=` line on stdout — never
#      `exists=false`. Before the failed-query-is-fatal policy, a dead
#      dedup query (rate limit, API outage, expired token) read as "no
#      open issue" in all three calling workflows
#      (scheduled-workflow-failure-issue.yml, startup-failure-patrol.yml,
#      alert-canary.yml), each of which then filed a duplicate
#      tracker/issue for something an open issue was already tracking;
#   7. a query that succeeds while warning on stderr keeps the warning
#      off stdout: stdout is still exactly the two-line contract (or
#      the one-line `exists=false`), so a successful-but-warned query
#      cannot corrupt the issue_number line the workflow strips with
#      sed — the same stream-separation contract canary-run-count's
#      suite holds its mode to.
#
# Usage: scripts/test_workflow_failure_notify_check_existing.sh
# Exit status: 0 if all assertions pass, 1 otherwise.

set -uo pipefail

# shellcheck source=scripts/test_lib.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/test_lib.sh"

REPO_ROOT="$(repo_root)"
SCRIPT="$REPO_ROOT/scripts/workflow_failure_notify.sh"

make_work_dir

# make_stub_gh <dir> <json_result>
# Writes a fake `gh` on PATH that records its argv to $dir/gh.argv and
# prints <json_result> (already-filtered jq output, one issue number per
# line or empty) to emulate `gh issue list ... --jq ...`.
make_stub_gh() {
  local dir="$1" jq_result="$2"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
printf '%s\n' "\$*" > "$dir/gh.argv"
if [ "\$1" != "issue" ] || [ "\$2" != "list" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
printf '%s' "$jq_result"
exit 0
STUB
  chmod +x "$dir/gh"
}

# make_failing_stub_gh <dir>
# Writes a fake `gh` on PATH whose `gh issue list` FAILS (exit 1) with
# a diagnostic on stderr — the dead-query case (rate limit, API outage,
# expired token) case 6 pins.
make_failing_stub_gh() {
  local dir="$1"
  mkdir -p "$dir"
  cat > "$dir/gh" <<STUB
#!/usr/bin/env bash
if [ "\$1" != "issue" ] || [ "\$2" != "list" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
echo "gh: error rate limit exceeded" >&2
exit 1
STUB
  chmod +x "$dir/gh"
}

# --- Case 1: exact match found → exists=true + issue_number ---
stub1="$work_dir/stub1"
make_stub_gh "$stub1" "4321"
output=$(PATH="$stub1:$PATH" \
  REPOSITORY="kubestellar/homebrew-tap" WORKFLOW_NAME="Fuzzing" \
  "$SCRIPT" check-existing-issue 2>&1)
code=$?
assert_exit_code "match-found exit" 0 "$code"
assert_contains "match-found exists=true" "$output" "exists=true"
assert_contains "match-found issue_number" "$output" "issue_number=4321"

argv="$(cat "$stub1/gh.argv")"
assert_contains "match-found argv subcommand" "$argv" "issue list"
assert_contains "match-found argv --repo" "$argv" \
  " --repo kubestellar/homebrew-tap"
assert_contains "match-found argv --state" "$argv" " --state open"
assert_contains "match-found argv --label" "$argv" " --label workflow-failure"
assert_contains "match-found argv --search" "$argv" \
  'in:title "Workflow failure: Fuzzing"'
assert_contains "match-found argv --json" "$argv" " --json number,title"

# --- Case 2: no match → exists=false only, no issue_number ---
stub2="$work_dir/stub2"
make_stub_gh "$stub2" ""
output=$(PATH="$stub2:$PATH" \
  REPOSITORY="kubestellar/homebrew-tap" WORKFLOW_NAME="Homebrew CI" \
  "$SCRIPT" check-existing-issue 2>&1)
code=$?
assert_exit_code "no-match exit" 0 "$code"
assert_contains "no-match exists=false" "$output" "exists=false"
assert_not_contains "no-match has no issue_number" "$output" "issue_number"

# --- Case 3: argv --search uses the exact workflow name ---
# Guards against a future edit that widens the --search term (e.g. to
# just the workflow name without the "Workflow failure: " prefix),
# which would risk the full-text search surfacing an unrelated issue
# before the jq exact-match filter gets a chance to reject it.
stub3="$work_dir/stub3"
make_stub_gh "$stub3" ""
output=$(PATH="$stub3:$PATH" \
  REPOSITORY="kubestellar/homebrew-tap" WORKFLOW_NAME="CodeQL Analysis" \
  "$SCRIPT" check-existing-issue 2>&1)
code=$?
assert_exit_code "search-term exit" 0 "$code"
assert_contains "search-term exists=false" "$output" "exists=false"
argv3="$(cat "$stub3/gh.argv")"
assert_contains "search-term uses full exact workflow name" "$argv3" \
  'in:title "Workflow failure: CodeQL Analysis"'

# --- Case 4: missing REPOSITORY → exit 1, useful message ---
output=$(env -u REPOSITORY PATH="$stub1:$PATH" \
  WORKFLOW_NAME="Fuzzing" \
  "$SCRIPT" check-existing-issue 2>&1)
code=$?
assert_exit_code "missing REPOSITORY exit" 1 "$code"
assert_contains "missing REPOSITORY message" "$output" \
  'missing required env var REPOSITORY'

# --- Case 5: missing WORKFLOW_NAME → exit 1, useful message ---
output=$(env -u WORKFLOW_NAME PATH="$stub1:$PATH" \
  REPOSITORY="kubestellar/homebrew-tap" \
  "$SCRIPT" check-existing-issue 2>&1)
code=$?
assert_exit_code "missing WORKFLOW_NAME exit" 1 "$code"
assert_contains "missing WORKFLOW_NAME message" "$output" \
  'missing required env var WORKFLOW_NAME'

# --- Case 6: a FAILED gh query is fatal — never exists=false ---
# The silent branch was the empty-$existing path: any gh failure handed
# the mode to exists=false/exit 0, which every calling workflow reads
# as "no open issue" and files a duplicate tracker/issue for. Red-first
# verified against the pristine mode: this case fails there (the mode
# printed exists=false and exited 0).
stub_dead="$work_dir/stub-dead"
make_failing_stub_gh "$stub_dead"
output=$(PATH="$stub_dead:$PATH" \
  REPOSITORY="kubestellar/homebrew-tap" WORKFLOW_NAME="Fuzzing" \
  "$SCRIPT" check-existing-issue 2>&1)
code=$?
assert_exit_code "dead-query exit" 1 "$code"
assert_contains "dead-query diagnostic" "$output" \
  "gh issue list failed for repo=kubestellar/homebrew-tap workflow=Fuzzing"
assert_not_contains "dead-query never prints exists=false" "$output" "exists="
assert_not_contains "dead-query never prints an issue number" "$output" "issue_number"

# --- Case 7: a successful query that warns on stderr stays off stdout ---
# gh can exit 0 while writing warnings to stderr (rate-limit notices,
# deprecation warnings). The workflow strips the issue_number line with
# sed, so a warning merged into stdout would corrupt that strip exactly
# the way canary-run-count's multi-line count once did.
stub_warn="$work_dir/stub-warn"
mkdir -p "$stub_warn"
cat > "$stub_warn/gh" <<STUB
#!/usr/bin/env bash
if [ "\$1" != "issue" ] || [ "\$2" != "list" ]; then
  echo "unexpected gh invocation: \$*" >&2
  exit 99
fi
echo "gh: warning deprecation notice" >&2
printf '4321'
exit 0
STUB
chmod +x "$stub_warn/gh"
stdout_only=$(PATH="$stub_warn:$PATH" \
  REPOSITORY="kubestellar/homebrew-tap" WORKFLOW_NAME="Fuzzing" \
  "$SCRIPT" check-existing-issue 2>/dev/null)
code=$?
assert_exit_code "warned-query exit" 0 "$code"
assert_contains "warned-query stdout keeps exists=true" "$stdout_only" "exists=true"
assert_contains "warned-query stdout keeps issue_number" "$stdout_only" "issue_number=4321"
assert_not_contains "warned-query stdout has no warning text" "$stdout_only" "deprecation notice"
warned_all=$(PATH="$stub_warn:$PATH" \
  REPOSITORY="kubestellar/homebrew-tap" WORKFLOW_NAME="Fuzzing" \
  "$SCRIPT" check-existing-issue 2>&1)
assert_contains "warned-query warning stays visible on stderr" "$warned_all" \
  "deprecation notice"

# --- Case 8: unknown-mode error message now lists check-existing-issue ---
output=$("$SCRIPT" not-a-real-mode 2>&1)
code=$?
assert_exit_code "unknown mode still exits 1" 1 "$code"
assert_contains "unknown mode message lists check-existing-issue" "$output" \
  'check-existing-issue'

if [ "$fail_count" -gt 0 ]; then
  echo "$fail_count assertion(s) failed"
  exit 1
fi
echo "All workflow_failure_notify.sh check-existing-issue assertions passed"
