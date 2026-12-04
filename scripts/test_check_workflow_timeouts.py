"""Tests for scripts/check_workflow_timeouts.py (workflow job-timeout gate)."""
from __future__ import annotations

import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import check_workflow_timeouts as gate

WORKFLOW = """\
name: demo
on:
  push:
    branches: [main]
jobs:
{jobs}
"""


def _job(name: str, body_lines: tuple[str, ...]) -> str:
    body = "\n".join(f"    {line}" for line in body_lines)
    return f"  {name}:\n{body}"


class ParseTests(unittest.TestCase):
    def test_job_properties_at_four_spaces_only(self):
        text = WORKFLOW.format(
            jobs=_job(
                "build",
                (
                    "runs-on: ubuntu-latest",
                    "steps:",
                    "      - run: echo hi",
                    "      - uses: actions/checkout@v7",
                    "        with:",
                    "          persist-credentials: false",
                    "timeout-minutes: 5",
                ),
            )
        )
        self.assertEqual(gate.jobs_with_properties(text), {"build": {"runs-on", "steps", "timeout-minutes"}})

    def test_property_line_before_any_job_key_is_ignored(self):
        # A four-space line directly under `jobs:` with no job key yet
        # (a malformed/hand-mangled workflow) must be dropped, not
        # attributed to a job: the parser guard `current is None`
        # returns before any jobs dict entry exists. The property is
        # then re-attributed to the first real job key that follows.
        text = (
            "name: demo\n"
            "on:\n"
            "  push:\n"
            "jobs:\n"
            "    runs-on: ubuntu-latest\n"
            "  build:\n"
            "    runs-on: ubuntu-latest\n"
        )
        self.assertEqual(gate.jobs_with_properties(text), {"build": {"runs-on"}})


class MissingTests(unittest.TestCase):
    def test_normal_job_without_timeout_is_reported(self):
        text = WORKFLOW.format(jobs=_job("build", ("runs-on: ubuntu-latest", "steps:", "      - run: echo hi")))
        self.assertEqual(gate.missing_timeouts(text), ["build"])

    def test_normal_job_with_timeout_passes(self):
        text = WORKFLOW.format(
            jobs=_job("build", ("runs-on: ubuntu-latest", "steps:", "      - run: echo hi", "timeout-minutes: 5"))
        )
        self.assertEqual(gate.missing_timeouts(text), [])

    def test_reusable_workflow_caller_is_exempt(self):
        # GitHub rejects timeout-minutes on a calling job, so the cap must
        # live in the reusable workflow; the gate must not demand it here.
        text = WORKFLOW.format(
            jobs=_job("call", ("uses: kubestellar/infra/.github/workflows/reusable-stale.yml@220beee", "secrets: inherit"))
        )
        self.assertEqual(gate.missing_timeouts(text), [])

    def test_step_uses_is_not_a_job_level_uses(self):
        # A `uses:` nested under `steps:` is six spaces deep: it must NOT make
        # the job look like a reusable-workflow caller.
        text = WORKFLOW.format(
            jobs=_job("build", ("runs-on: ubuntu-latest", "steps:", "      - uses: actions/checkout@v7", "      - run: echo hi"))
        )
        self.assertEqual(gate.missing_timeouts(text), ["build"])

    def test_workflow_without_jobs_block_is_ignored(self):
        self.assertEqual(gate.missing_timeouts("name: demo\non:\n  push:\n"), [])


class RepoTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / ".github/workflows").mkdir(parents=True)

    def tearDown(self):
        self._tmp.cleanup()

    def _write(self, jobs: str) -> None:
        (self.root / ".github/workflows/demo.yml").write_text(WORKFLOW.format(jobs=jobs))

    def test_check_all_reports_job_and_file(self):
        self._write(_job("build", ("runs-on: ubuntu-latest", "steps:", "      - run: echo hi")))
        self.assertEqual(gate.check_all(self.root), [".github/workflows/demo.yml: job 'build' has no timeout-minutes"])

    def test_main_exit_codes(self):
        self._write(_job("build", ("runs-on: ubuntu-latest", "steps:", "      - run: echo hi")))
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(gate.main(["--root", str(self.root)]), 1)
        self.assertIn("workflow job-timeout gate: FAIL", err.getvalue())
        self._write(_job("build", ("runs-on: ubuntu-latest", "steps:", "      - run: echo hi", "timeout-minutes: 5")))
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(gate.main(["--root", str(self.root)]), 0)
        self.assertIn("OK", out.getvalue())


if __name__ == "__main__":
    unittest.main()
