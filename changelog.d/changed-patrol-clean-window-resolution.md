## What changed

- The startup-failure patrol now posts the all-clear on the
  burst-tracking issue when a window comes back clean: a new
  `clean-window-body` mode in `scripts/startup_failure_patrol.sh`
  renders the resolution comment (clean window, close condition,
  patrol-run link), and the workflow gains a
  `Comment resolution on existing issue for a clean window` step gated
  on `run_count == 0` plus an open dedup issue.
- The dedup `Check for existing open issue` step now also runs on a
  clean window (`if: always() && steps.list.outcome == 'success'`),
  since the resolution step needs to know whether a tracking issue is
  still open; a failed query still skips it.
- The `PATROL_SUMMARY` record's `action` vocabulary gains
  `clean_window` (a clean window with an open tracking issue that got
  the resolution comment), keeping `none` for a clean window with no
  open issue.
- `runbooks/scheduled-workflow-failure.md`'s Closing the Loop section
  documents the delivered all-clear, and
  `scripts/test_startup_failure_patrol.sh` pins the new mode's body
  contract, lookback override, missing-env and stdout-only behavior.

## Why

The burst-tracking issue's own close condition ("closes when the burst
clears and a patrol window reports a clean pass") had no detector for
its second half: on a clean window every patrol step was skipped, so
the patrol went silent exactly when the issue was waiting for its
all-clear (#867). The resolution comment closes that loop while keeping
the close itself a human act.

Refs #867
