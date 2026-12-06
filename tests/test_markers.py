# ABOUTME: Checks which command selects which tests: the gate's integration run never selects the
# ABOUTME: tests that need Michael's netcup checkout, login and ~/repos; only `-m netcup` does (#41).
import re
import subprocess
import sys

from conftest import REPO_ROOT

# The tests that pass only as the canonical checkout's owner on netcup (question 3168).
NETCUP_TESTS = {
    "tests/test_canonical_checkout.py::test_canonical_checkout_is_on_staging_at_or_after_f1462b1",
    "tests/test_canonical_checkout.py::test_capture_session_runs_to_the_end_against_the_live_collector",
    "tests/test_repo_paths.py::test_every_documented_path_is_in_a_checkout",
}

OFFLINE_MARKS = "not integration and not netcup"


def _selected(marks):
    """The test ids `pytest -m <marks>` selects in this repo, without running any."""
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "--collect-only", "-q",
         "-m", marks],
        cwd=REPO_ROOT, capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return {line for line in result.stdout.splitlines() if "::" in line}


def test_netcup_selects_exactly_the_tests_that_need_michaels_netcup_checkout():
    assert _selected("netcup") == NETCUP_TESTS


def test_the_gates_integration_run_selects_no_netcup_test():
    selected = _selected("integration")
    assert selected, "`-m integration` selected nothing"
    assert not selected & NETCUP_TESTS


def test_the_offline_run_selects_no_netcup_test():
    selected = _selected(OFFLINE_MARKS)
    assert selected, f"`-m {OFFLINE_MARKS}` selected nothing"
    assert not selected & NETCUP_TESTS


def test_the_documented_test_command_leaves_out_the_netcup_tests():
    agents = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    command = re.search(r"^Test command: `(.*)`$", agents, re.MULTILINE)
    assert command, "AGENTS.md has no `Test command:` line"
    assert command.group(1) == f'uv run pytest -m "{OFFLINE_MARKS}"'
