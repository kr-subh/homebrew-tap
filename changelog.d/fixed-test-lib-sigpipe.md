## What changed

- `scripts/test_lib.sh`'s `assert_grep`, `assert_contains`, and
  `assert_not_contains` helpers no longer pipe `printf` into
  `grep -q`. Under `set -o pipefail`, `grep -q` exits as soon as it
  matches while the writer is still writing, so the writer can take
  SIGPIPE (exit 141) and the whole pipeline reports failure even with
  the needle present: a false negative at roughly 0.5-1.5% per call on
  the ~30-38KB haystacks the usage-header assertions feed in. The
  helpers now pipe to plain `grep`/`grep -F` with stdout redirected to
  /dev/null, which reads all stdin, cannot race the writer, and keeps
  exit-status semantics identical.
- `scripts/test_test_lib.sh` gained a SIGPIPE-race regression test
  that hammers each helper 2000 times with the repository's largest
  shell script as the haystack. Red-first verified: the `grep -q`
  shape returns 78 wrong verdicts in 6000 iterations; the fixed shape
  returns zero.
