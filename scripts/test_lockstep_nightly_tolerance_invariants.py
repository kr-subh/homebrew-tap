#!/usr/bin/env python3
"""Direct coverage for the lockstep version-gap rejection inside
``CrossFormulaInvariants.test_ops_and_deploy_share_a_single_version``.

The parent test in ``test_crossformula_invariants.py`` runs against
the real ``Formula/*.rb`` files; in steady state they share an
identical version string, which means the ``versions differ``
rejection path is **never executed** by the existing suite.

Until #839 that path carried a one-day nightly-rollover tolerance
(#278): the upstream nightly pipeline once bumped the two formulae in
separate commits, and the minutes between them had to be tolerated so
CI stayed green. Upstream no longer publishes nightlies to this tap at
all (kubestellar/console#25207 and kubestellar/kubestellar-mcp#1417
withhold the tap token on nightly releases, verified on their first
nightly cycle, 2026-12-05), so the tolerance had nothing left to
cover: any nightly version reaching ``Formula/`` is now itself a
regression of one of those withholds, and the invariant was tightened
to fail on any version gap, nightly-stamped or not, matching exactly
what ``scripts/validate_formulae.py``'s LOCKSTEP_GROUPS check does.

This module drives the parent test method with synthetic in-memory
formulae so the rejection path is exercised in both directions:

  * identical versions: passes silently (the steady state)
  * one-day nightly gap: FAILS (the shape #278 used to tolerate)
  * two-day and seven-day nightly gaps: FAIL
  * one-day gap across a month boundary: FAILS (guards that the
    rejection is not accidentally narrowed to same-month stamps)
  * same base, different nightly stamps, different days: FAILS
  * different base semver with matching nightly stamps: FAILS
  * one nightly + one non-nightly version: FAILS
  * both non-nightly versions but different: FAILS

If someone re-introduces a tolerance for nightly versions, the
one-day-gap cases here go green-when-they-should-be-red, which is the
exact regression class the module exists to catch.

Runnable the same way as the sibling test modules::

    python3 scripts/test_lockstep_nightly_tolerance_invariants.py
"""

import textwrap
import unittest

from test_crossformula_invariants import CrossFormulaInvariants


def _synthetic_formula(name: str, version: str) -> str:
    """Return a minimal Ruby formula body just complete enough for the
    ``VERSION_RE`` scan inside the parent test to find the version.
    The parent test never parses URLs or sha256 for this check, so a
    stub body is sufficient.
    """
    class_name = "".join(part.capitalize() for part in name.split("-"))
    return textwrap.dedent(
        f"""\
        # frozen_string_literal: true
        class {class_name} < Formula
          desc "stub"
          homepage "https://example.invalid/"
          version "{version}"
          license "Apache-2.0"
        end
        """
    )


def _run_lockstep_check(versions: dict) -> None:
    """Instantiate CrossFormulaInvariants and drive the lockstep test
    with the supplied synthetic version map. Re-raises whatever
    assertion the parent test raises so the caller can assert on it.
    """
    tc = CrossFormulaInvariants("test_ops_and_deploy_share_a_single_version")
    tc.formulae = {
        name: _synthetic_formula(name, ver) for name, ver in versions.items()
    }
    tc.test_ops_and_deploy_share_a_single_version()


class NightlyRolloverToleranceBranch(unittest.TestCase):
    """Exercises the ``versions differ`` rejection of the lockstep check.

    The class name keeps the historical reference (#278, #839): this
    is where the one-day nightly-rollover tolerance lived and where
    its re-introduction would first show up.
    """

    def test_identical_versions_pass(self):
        # Steady state: the real Formula/ pair always takes this path.
        _run_lockstep_check({
            "kubestellar-ops": "0.9.25",
            "kubestellar-deploy": "0.9.25",
        })

    def test_identical_nightly_versions_pass(self):
        # Even a matching nightly pair passes the *lockstep* invariant
        # (the pair moves together); the nightly-channel WARN in
        # validate_formulae.py is what flags a nightly in Formula/ at
        # all, and the crossformula check stays scoped to the pair.
        _run_lockstep_check({
            "kubestellar-ops": "0.9.26-nightly.20261204",
            "kubestellar-deploy": "0.9.26-nightly.20261204",
        })

    def test_one_day_nightly_gap_fails(self):
        # The exact shape #278's tolerance existed for: same base
        # semver, nightly stamps one calendar day apart. Since the
        # upstream nightly publish path was closed (console#25207 /
        # kubestellar-mcp#1417), this state can only reappear as a
        # regression of one of those withholds, so it must fail.
        with self.assertRaises(AssertionError) as ctx:
            _run_lockstep_check({
                "kubestellar-ops": "0.9.26-nightly.20261204",
                "kubestellar-deploy": "0.9.26-nightly.20261205",
            })
        self.assertIn("must share the same version", str(ctx.exception))

    def test_one_day_gap_across_month_boundary_fails(self):
        # Guards that the rejection is not accidentally narrowed to
        # same-month stamps: 2026-08-31 -> 2026-09-01 is a one-day
        # calendar gap even though the numeric stamp jumps by 71.
        with self.assertRaises(AssertionError) as ctx:
            _run_lockstep_check({
                "kubestellar-ops": "0.3.39-nightly.20260831",
                "kubestellar-deploy": "0.3.39-nightly.20260901",
            })
        self.assertIn("must share the same version", str(ctx.exception))

    def test_two_day_nightly_gap_fails(self):
        with self.assertRaises(AssertionError) as ctx:
            _run_lockstep_check({
                "kubestellar-ops": "0.3.39-nightly.20260829",
                "kubestellar-deploy": "0.3.39-nightly.20260831",
            })
        self.assertIn("must share the same version", str(ctx.exception))

    def test_seven_day_nightly_gap_fails(self):
        with self.assertRaises(AssertionError) as ctx:
            _run_lockstep_check({
                "kubestellar-ops": "0.3.39-nightly.20260822",
                "kubestellar-deploy": "0.3.39-nightly.20260829",
            })
        self.assertIn("must share the same version", str(ctx.exception))

    def test_different_base_semver_fails_even_with_matching_stamps(self):
        # Same nightly date but different base version: still a gap.
        with self.assertRaises(AssertionError) as ctx:
            _run_lockstep_check({
                "kubestellar-ops": "0.3.39-nightly.20260829",
                "kubestellar-deploy": "0.3.40-nightly.20260829",
            })
        self.assertIn("must share the same version", str(ctx.exception))

    def test_nightly_plus_non_nightly_fails(self):
        # One nightly + one stable version: the shape the goreleaser
        # intermediate commits used to leave behind (e.g. 4d0d49e,
        # 2026-11-24, ops nightly vs deploy stable). The validator
        # always failed this; now the invariant test does too.
        with self.assertRaises(AssertionError) as ctx:
            _run_lockstep_check({
                "kubestellar-ops": "0.9.25-nightly.20261124",
                "kubestellar-deploy": "0.9.24",
            })
        self.assertIn("must share the same version", str(ctx.exception))

    def test_two_distinct_non_nightly_versions_fail(self):
        # Neither side is a nightly build: plain stable drift.
        with self.assertRaises(AssertionError) as ctx:
            _run_lockstep_check({
                "kubestellar-ops": "0.3.39",
                "kubestellar-deploy": "0.3.40",
            })
        self.assertIn("must share the same version", str(ctx.exception))

    def test_missing_lockstep_formula_fails(self):
        # The parent test asserts both lockstep formulae are present
        # before it inspects versions. This anchors that pre-check so a
        # future refactor cannot silently drop the guard.
        with self.assertRaises(AssertionError) as ctx:
            _run_lockstep_check({
                "kubestellar-ops": "0.3.39-nightly.20260829",
                # kubestellar-deploy intentionally absent
            })
        self.assertIn("lockstep formulae", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
