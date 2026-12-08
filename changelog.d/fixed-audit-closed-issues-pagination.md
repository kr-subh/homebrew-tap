## What changed

- `scripts/check_burst_tracker_closes.py`: the live `--audit` mode now
  reads the closed-issue listing to its end. `audit_repository()`
  previously issued one `repos/{repo}/issues?state=closed&per_page=100`
  call with no page loop, so the audit saw only the newest 100 of the
  listing's ~907 closed items (closed issues AND closed PRs, newest
  first) - every merged PR pushes roughly 8-10 closed items past page
  1, and once a closed tracker leaves the first page its premature
  close produced no verdict while `--audit` still exited clean. The
  read is now a paged walk (`&page=N` until a short page returns),
  with a 50-page cap that raises instead of auditing a truncated
  listing - the same truncation-polarity rule the patrol's list-runs
  mode carries. Each tracker's comment read stays single-page, now
  with a measured-bound note beside it (11/2/5 comments across the
  three then-closed trackers on 2026-12-08).
- `scripts/test_check_burst_tracker_closes.py`: new
  `AuditPaginationTests` class - 4 tests pinning the walk: a tracker
  on page 2 must produce a verdict (red-first against the unpaged
  original: the pristine code returns none), a 202-item listing stops
  after its 1-item page 3, an empty first page is a complete read,
  and a listing still full at the page cap raises "truncated read".
  The existing `AuditRepositoryTests` fixtures moved to the paged path
  shape the walk now requests.
- `runbooks/scheduled-workflow-failure.md`: the audit-script bullet in
  Closing the Loop now records the paged walk, the loud page cap, and
  the single-page comment bound, so the next reader knows the bounds
  were measured, not overlooked.

## Why

This is the tap-side live instance of the accepted console#25472 gate
proposal ("production scripts read GitHub REST list endpoints
page-1-only"), which its instance-3 note named as this follow-up. The
gate itself (`scripts/check-api-list-pagination.py`, console PR
#25538) enforces the class for console's surfaces only. The failure
mode here is silent by construction: a closed tracker beyond page 1 is
simply omitted from the verdict list, `--audit` exits 0, and the
runbook's per-day continuity record (#867 -> #890 -> #906) loses its
close-event receipts as merges accumulate - the defining property of
the accepted class.

## Follow-up repairs (same PR)

- The page-cap test's fixture map was shrunk from 50 pages to 3 (the
  cap is patched down for the test's duration) so the suite's fixture
  payload stays small.
- The page walk was restructured from a `for page in range(...)` loop
  to an explicit `while True` with `break`/`raise` exits. The for-form
  carried a structurally unreachable range-exhaustion edge (at the
  final page the walk always breaks or raises, so the for-statement
  never falls through to its natural end), which left the 100% branch
  ratchet red at 99% with the single dead arc `157->173`. The
  while-form has no dead edge: every arc is either the loop-back or an
  explicit exit, so the ratchet stays honest without any pragma.
- `AuditPaginationTests` now subclasses `AuditRepositoryTests` instead
  of copying its `_patch_gh` fixture-map block, which the jscpd
  duplication ratchet flagged as a new 13-line clone (the suite's
  baseline is 0).
