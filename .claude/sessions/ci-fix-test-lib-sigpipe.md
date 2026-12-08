# Session notes — ci/fix-test-lib-sigpipe (PR #908)

- 2026-12-08 ~12:10Z (scanner): baseline triage said FIX_DIFF (isolated, base green).
  Read the shellcheck log: the PR's own sigpipe-race section tripped SC2012
  (`ls -S` selection) + SC2034 x3 (unused 2000-iteration loop counters). Pushed
  0cc8b43 annotating all four sites with the repo's justified disable-directive
  convention (precedent test_brew_tap_setup.sh:101 SC2034, file-header SC2016).
  No behavior change. Awaiting CI; sweep merges when green.
