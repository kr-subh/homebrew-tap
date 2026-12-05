## What changed

- Tightened `scripts/test_crossformula_invariants.py`'s ops/deploy lockstep
  check: the one-day nightly-rollover tolerance added in #278 is removed, so
  any version gap between `kubestellar-ops.rb` and `kubestellar-deploy.rb`
  fails, nightly-stamped or not.
- `scripts/test_lockstep_nightly_tolerance_invariants.py` now pins that
  tightening: the exact one-day-gap shapes #278 used to tolerate are
  regression-tested as failures.
- The nightly-channel postmortem's two open Action Items are resolved
  (tolerance tightened; a dedicated `kc-agent-nightly` formula declined for
  now), and `scripts/test_nightly_channel_postmortem_drift.py` pins both
  rulings in the document.

## Why

Upstream no longer publishes nightlies to this tap:
kubestellar/console#25207 and kubestellar/mcp#1417 withhold the tap token on
nightly releases (verified 2026-12-05), so the tolerance's only covered
state (the minutes between the two goreleaser nightly commits) can no longer
be produced by a legitimate publish. Any nightly version reaching `Formula/`
is now itself a regression of one of those withholds and must fail loudly.
The validator's `LOCKSTEP_GROUPS` check never carried the tolerance, so this
restores parity between the invariant test and the check CI actually runs.

Closes #839 (remainder: both open Action Items implemented).
