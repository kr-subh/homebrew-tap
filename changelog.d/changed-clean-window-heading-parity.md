## What changed

- `scripts/test_clean_window_heading_parity.py` (new): pins the
  clean-window all-clear heading across its two owners, mirroring the
  existing bash/Python parity suites
  (`test_emit_summary_parity.py`,
  `test_verify_release_artifacts_parser_parity.py`). It runs the real
  `startup_failure_patrol.sh clean-window-body` mode and asserts its
  first output line is byte-identical to
  `check_burst_tracker_closes.py`'s `CLEAN_WINDOW_HEADING`, plus a
  source-level pin that the bash renderer still writes the heading
  from a single literal printf line (the greppable landing spot when
  the parity assertion fails).

## Why

The close-event audit added in #897 keys its all-clear detection on a
byte-exact heading that two files must keep in agreement by hand: the
bash mode that renders the evidence comment and the Python constant
that matches it. Neither suite pinned the other side, so a wording
change that updated the renderer and its own shell test in the same PR
left every suite green (36/36 shell, all Python) while the audit
silently reclassified every genuinely-compliant close as a contract
violation - verified red-first by editing both files together before
this test existed. The contract's other half (the tracker title the
audit filters on) already had exactly this cross-module pin
(`test_tracker_title_is_the_stable_filing_key`); the heading was the
one hand-synced string left unpinned.
