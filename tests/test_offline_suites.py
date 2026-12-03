"""Run every offline check suite under pytest.

The suites in evals/ are plain scripts: they print PASS/FAIL per case, but they exit with
code 0 even when a case fails. That is fine for reading output by hand, but a CI job would
stay green on a failure. This file runs each suite in its own process and fails unless the
suite reports that every case passed ("Passed N/N") and exits cleanly.
"""

import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

# Offline suites only: scripted nodes and temporary databases, no Ollama needed.
SUITES = [
    "hybrid_check",
    "scoring_check",
    "delete_check",
    "decision_check",
    "sse_check",
    "api_check",
    "persistence_check",
    "events_check",
    "streaming_check",
    "hitl_check",
    "planner_check",
    "placeholder_check",
    "chat_guard_check",
    "robustness_check",
]


@pytest.mark.parametrize("suite", SUITES)
def test_suite_passes_every_case(suite):
    result = subprocess.run(
        [sys.executable, "-m", f"evals.{suite}"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=300,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output
    match = re.search(r"Passed (\d+)/(\d+)", result.stdout)
    assert match, f"no 'Passed N/N' line in the output:\n{output}"
    passed, total = int(match.group(1)), int(match.group(2))
    assert total > 0 and passed == total, output