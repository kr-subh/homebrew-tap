"""Gate: every CI-invoked production script must be on the 100% ratchet.

Implements the gate accepted in kubestellar/homebrew-tap#816 (maintainer
decision, 2026-12-04). Three landed changes each forgot to add a new
CI-invoked production script to the coverage ratchet's include list, and
each time the miss was caught only after the module had already shipped:

  * #510 missed ``scripts/formula_test_fixtures.py``;
  * #518 missed ``scripts/coverage_gate.py`` itself (the gate was not
    guarded);
  * #814 missed ``scripts/check_workflow_paths.py`` (#793) and
    ``scripts/check_workflow_timeouts.py`` (#807).

The ratchet membership list in ``.coveragerc`` (kept in sync with
``scripts/coverage_gate.py``'s ``--include`` default by
``scripts/test_coverage_gate_include_parity.py``) is maintained by hand,
and nothing failed when a new production script that CI invokes was
simply absent from it: the parity test enforces that the two lists are
identical, non-empty and point at existing files, not that they are
complete. A module could be 100% covered by unit tests and still
silently un-ratcheted, so a regression below the floor landed green.

This test closes that gap by making membership mandatory-by-default. It
collects every non-test ``scripts/*.py`` module a workflow invokes
(directly or one import level deep, exactly what
``scripts/check_workflow_paths.py``'s ``referenced_files()`` returns
today) and fails while any collected module is missing from
``.coveragerc``'s ``[run] include`` list. The escape hatch is a literal
exclusion in ``RATCHET_EXCLUSIONS`` below, which must carry a reason
comment, so an opt-out is always a diff line a reviewer can question.

#880 added a second collection source. The workflow-named set cannot see
a ``scripts/lib_*.py`` helper that only discovered ``test_*.py`` suites
import: no workflow names the suite, and the suite is not a production
module, so the one-import-level expansion from a workflow reference
never reaches the helper. ``lib_wiring_doc_drift.py`` (extracted in
#873, PR #873's 96c9176) shipped exactly that way - off the ratchet
while every gate stayed green - so the duty set now also includes every
non-test ``scripts/lib_*.py`` module at least one ``scripts/test_*.py``
suite imports (the ``lib_`` prefix is this repository's stated
convention for shared non-test code, established by
``lib_emit_summary``). A ``lib_`` helper with no importing suite is not
collected: nothing exercises it, which the discovery-time import scan
reports separately as dead code to delete, not to ratchet.

Runs as part of the existing ``scripts/test_*.py`` discovery in
``.github/workflows/validate-formulae.yml``'s "Run all scripts/test_*.py
unit tests" step: no new workflow job, no new tooling.
"""
from __future__ import annotations

import configparser
import tempfile
import unittest
from pathlib import Path

import check_workflow_paths as workflow_paths

REPO_ROOT = Path(__file__).resolve().parent.parent

# Modules deliberately excluded from mandatory ratchet membership. An
# entry must name a module CI actually invokes (the stale-exclusion test
# below fails otherwise) and must carry a reason comment, so every
# opt-out is a diff line a reviewer can question (#816).
RATCHET_EXCLUSIONS: frozenset[str] = frozenset(
    {
        # scripts/__init__.py: the scripts package marker / sys.path
        # shim. It carries no production logic, only the import-path
        # setup the test modules need (see its module docstring), so the
        # 100% floor does not apply to it.
        "scripts/__init__.py",
    }
)


def _ci_invoked_scripts(root: Path) -> dict[str, set[str]]:
    """Map each non-test ``scripts/*.py`` module CI invokes to its workflows.

    A module counts as invoked when any ``.github/workflows/*.yml`` or
    ``*.yaml`` names it, directly or one import level deep - exactly the
    dependency set ``check_workflow_paths.py``'s ``referenced_files()``
    computes for its own gate, reused here so the two gates can never
    disagree about what CI runs.
    """
    workflow_dir = root / ".github" / "workflows"
    workflows = sorted(workflow_dir.glob("*.yml")) + sorted(workflow_dir.glob("*.yaml"))
    collected: dict[str, set[str]] = {}
    for workflow in workflows:
        rel = workflow.relative_to(root).as_posix()
        text = workflow.read_text(encoding="utf-8")
        for ref in workflow_paths.referenced_files(root, rel, text):
            name = Path(ref).name
            if ref.startswith("scripts/") and ref.endswith(".py") and not name.startswith("test_"):
                collected.setdefault(ref, set()).add(rel)
    return collected


def _discovery_imported_libs(root: Path) -> dict[str, set[str]]:
    """Map each non-test ``scripts/lib_*.py`` module to its importing suites.

    The second duty-set source (#880): a workflow never names a
    ``test_*.py`` suite (unittest discovers it), so a ``lib_`` helper
    only those suites import is invisible to
    ``_ci_invoked_scripts``'s one-import-level expansion. Importers are
    found with the same ``PY_IMPORT_RE`` extraction
    ``check_workflow_paths.py`` applies to production scripts, so the
    two scans cannot disagree about what an import statement is. Only
    suites that exist on disk count; a ``lib_`` module with no importer
    is dead code (delete it), not a ratchet duty.
    """
    scripts_dir = root / "scripts"
    collected: dict[str, set[str]] = {}
    for suite in sorted(scripts_dir.glob("test_*.py")):
        body = suite.read_text(encoding="utf-8", errors="replace")
        for a, b in workflow_paths.PY_IMPORT_RE.findall(body):
            helper = scripts_dir / f"{a or b}.py"
            if helper.is_file() and helper.name.startswith("lib_"):
                ref = f"scripts/{helper.name}"
                collected.setdefault(ref, set()).add(f"scripts/{suite.name}")
    return collected


def _ratchet_modules(root: Path) -> set[str]:
    """The ``[run] include`` module set from ``root``'s ``.coveragerc``."""
    parser = configparser.ConfigParser()
    with (root / ".coveragerc").open(encoding="utf-8") as handle:
        parser.read_file(handle)
    raw = parser["run"]["include"]
    return {line.strip() for line in raw.splitlines() if line.strip()}


def _duty_set(root: Path) -> dict[str, set[str]]:
    """Modules the ratchet must cover, mapped to what makes each a duty.

    Union of the two sources: workflow-invoked scripts (#816) and
    discovery-imported ``lib_`` helpers (#880). A module found by both
    keeps both evidence sets (the workflow names and the importing
    suites), so the failure message can say why each module is a duty.
    """
    duty: dict[str, set[str]] = {}
    for source in (_ci_invoked_scripts(root), _discovery_imported_libs(root)):
        for module, evidence in source.items():
            duty.setdefault(module, set()).update(evidence)
    return duty


def _missing_ratchet_modules(
    root: Path, exclusions: frozenset[str] = RATCHET_EXCLUSIONS
) -> list[str]:
    """Sorted production modules the ratchet must cover but does not."""
    return sorted(set(_duty_set(root)) - _ratchet_modules(root) - exclusions)


def _remedy(missing: list[str], duty: dict[str, set[str]]) -> str:
    """The failure message naming the module and the two files to edit."""
    lines = ["Production script(s) missing from the 100% coverage ratchet:"]
    for module in missing:
        lines.append(f"  {module}  (a duty via {', '.join(sorted(duty[module]))})")
    lines += [
        "",
        "Add each module to BOTH of these files (they must stay in sync;",
        "scripts/test_coverage_gate_include_parity.py fails if only one changes):",
        "  * .coveragerc's [run] include list",
        "  * scripts/coverage_gate.py's --include default",
        "",
        "If partial coverage is deliberate, name the module in RATCHET_EXCLUSIONS",
        "in scripts/test_coverage_ratchet_membership.py with a reason comment,",
        "so the opt-out is a diff line a reviewer can question",
        "(kubestellar/homebrew-tap#816).",
    ]
    return "\n".join(lines)


SYNTHETIC_WORKFLOW = """\
name: demo
on:
  push:
    branches: [main]
jobs:
  demo:
    runs-on: ubuntu-latest
    steps:
      - run: python3 scripts/{invoked}
"""


def _make_repo(
    tmp: str,
    ratchet: list[str],
    invoked: str,
    invoked_body: str = "SENTINEL = 0\n",
    extra_files: dict[str, str] | None = None,
) -> Path:
    """A minimal repo whose demo workflow invokes ``scripts/<invoked>``.

    ``ratchet`` is the ``.coveragerc`` include list to plant, so a test
    can control exactly which modules the synthetic ratchet covers.
    """
    root = Path(tmp)
    (root / ".github" / "workflows").mkdir(parents=True)
    (root / "scripts").mkdir()
    include = "".join(f"    {entry}\n" for entry in ratchet)
    (root / ".coveragerc").write_text(f"[run]\ninclude =\n{include}", encoding="utf-8")
    (root / ".github" / "workflows" / "demo.yml").write_text(
        SYNTHETIC_WORKFLOW.format(invoked=invoked), encoding="utf-8"
    )
    (root / "scripts" / invoked).write_text(invoked_body, encoding="utf-8")
    for name, body in (extra_files or {}).items():
        (root / "scripts" / name).write_text(body, encoding="utf-8")
    return root


class MechanismTests(unittest.TestCase):
    """The gate fires on a synthetic repo, so real drift fails CI."""

    def test_invoked_module_missing_from_ratchet_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, ratchet=["scripts/unrelated.py"], invoked="prod_helper.py")
            self.assertEqual(_missing_ratchet_modules(root), ["scripts/prod_helper.py"])

    def test_invoked_module_listed_in_ratchet_is_not_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, ratchet=["scripts/prod_helper.py"], invoked="prod_helper.py")
            self.assertEqual(_missing_ratchet_modules(root), [])

    def test_excluded_module_is_not_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, ratchet=[], invoked="prod_helper.py")
            self.assertEqual(
                _missing_ratchet_modules(root, frozenset({"scripts/prod_helper.py"})),
                [],
            )

    def test_remedy_names_module_and_its_duty_evidence(self):
        # The failure message must name the missing module and what
        # makes it a duty, so the two files to edit are actionable from
        # the CI log alone (the loop body of _remedy, otherwise covered
        # only on a red real-repo run).
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(
                tmp,
                ratchet=["scripts/entry.py"],
                invoked="entry.py",
                extra_files={
                    "lib_shared_drift.py": "VALUE = 1\n",
                    "test_uses_lib_shared.py": "import lib_shared_drift\n",
                },
            )
            duty = _duty_set(root)
            message = _remedy(["scripts/lib_shared_drift.py"], duty)
            self.assertIn(
                "scripts/lib_shared_drift.py  (a duty via "
                "scripts/test_uses_lib_shared.py)",
                message,
            )
            self.assertIn(".coveragerc's [run] include list", message)
            self.assertIn("RATCHET_EXCLUSIONS", message)

    def test_helper_imported_by_invoked_script_is_reported(self):
        # One import level deep: a helper the CI-invoked script imports
        # is as production as the script itself, so it must be ratcheted
        # too (the same expansion check_workflow_paths.py applies).
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(
                tmp,
                ratchet=["scripts/entry.py"],
                invoked="entry.py",
                invoked_body="import helper_mod\n",
                extra_files={"helper_mod.py": "VALUE = 1\n"},
            )
            self.assertEqual(_missing_ratchet_modules(root), ["scripts/helper_mod.py"])

    def test_test_modules_are_never_collected(self):
        # scripts/test_*.py files are tests, not production: the
        # membership duty does not apply to them (see the .coveragerc
        # comment for why they are excluded from the 100% floor).
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(tmp, ratchet=[], invoked="test_prod_helper.py")
            self.assertEqual(_missing_ratchet_modules(root), [])

    def test_lib_imported_only_by_discovered_suite_is_reported(self):
        # The #880 shape: no workflow names the suite that imports the
        # helper, so the workflow-named duty set cannot see it. The
        # discovery scan must report the helper as a ratchet duty even
        # though _ci_invoked_scripts collects nothing here (the only
        # invoked module is the unrelated entry script).
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(
                tmp,
                ratchet=["scripts/entry.py"],
                invoked="entry.py",
                extra_files={
                    "lib_shared_drift.py": "VALUE = 1\n",
                    "test_uses_lib_shared.py": "import lib_shared_drift\n",
                },
            )
            self.assertEqual(_ci_invoked_scripts(root).keys(), {"scripts/entry.py"})
            self.assertEqual(
                _discovery_imported_libs(root),
                {"scripts/lib_shared_drift.py": {"scripts/test_uses_lib_shared.py"}},
            )
            self.assertEqual(
                _missing_ratchet_modules(root), ["scripts/lib_shared_drift.py"]
            )

    def test_lib_with_no_importing_suite_is_not_a_duty(self):
        # A lib_ helper no suite imports is dead code to delete, not a
        # module to ratchet: collecting it would force the ratchet to
        # hold a file no test executes (guaranteed 0%), which the
        # discovery-time import scan reports separately instead.
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(
                tmp,
                ratchet=["scripts/entry.py"],
                invoked="entry.py",
                extra_files={"lib_orphan.py": "VALUE = 1\n"},
            )
            self.assertEqual(_discovery_imported_libs(root), {})
            self.assertEqual(_missing_ratchet_modules(root), [])

    def test_non_lib_helper_imported_by_suite_is_not_collected(self):
        # The discovery scan is scoped to the lib_ prefix, this
        # repository's convention for shared non-test code: a helper
        # with another name imported by a suite only is out of scope
        # here (the workflow-named source governs production scripts;
        # suites importing arbitrary modules is a different question).
        with tempfile.TemporaryDirectory() as tmp:
            root = _make_repo(
                tmp,
                ratchet=["scripts/entry.py"],
                invoked="entry.py",
                extra_files={
                    "helper_mod.py": "VALUE = 1\n",
                    "test_uses_helper_mod.py": "import helper_mod\n",
                },
            )
            self.assertEqual(_discovery_imported_libs(root), {})
            self.assertEqual(_missing_ratchet_modules(root), [])

    def test_repo_without_workflows_collects_nothing(self):
        # An empty workflow directory must not crash the collection (and
        # the real-repo test below guards against it passing vacuously).
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".github" / "workflows").mkdir(parents=True)
            (root / "scripts").mkdir()
            (root / ".coveragerc").write_text("[run]\ninclude =\n", encoding="utf-8")
            self.assertEqual(_ci_invoked_scripts(root), {})
            self.assertEqual(_missing_ratchet_modules(root), [])


class RealRepoTests(unittest.TestCase):
    maxDiff = None

    def test_every_production_module_is_ratcheted(self):
        duty = _duty_set(REPO_ROOT)
        # Layout guard: an empty collection means the workflow directory
        # moved or the glob stopped matching, not a clean pass - the gate
        # would go green while checking nothing (the same silent-skip
        # class the parity test's non-empty assertion guards against).
        self.assertTrue(duty, "no workflows scanned; repository layout changed?")
        # Layout guard for the second source (#880): the repo carries
        # discovered lib_ helpers today, so an empty discovery scan
        # means the glob or the import regex stopped matching.
        self.assertTrue(
            _discovery_imported_libs(REPO_ROOT),
            "no discovered lib_ helper collected; repository layout changed?",
        )
        missing = _missing_ratchet_modules(REPO_ROOT)
        self.assertEqual(missing, [], msg=_remedy(missing, duty))

    def test_every_exclusion_names_a_module_the_duty_set_holds(self):
        # A stale exclusion (module renamed, retired, or no longer named
        # by any workflow or suite) matches nothing and rots the
        # allowlist into an unreviewable grab-bag; delete it instead.
        duty = _duty_set(REPO_ROOT)
        for module in sorted(RATCHET_EXCLUSIONS):
            self.assertIn(
                module,
                duty,
                msg=(
                    f"{module} is excluded from the ratchet but no workflow "
                    "invokes it and no suite imports it; delete the stale "
                    "exclusion."
                ),
            )


if __name__ == "__main__":
    unittest.main()
