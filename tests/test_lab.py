import subprocess
import sys
from pathlib import Path

import pytest

from mcpgw.lab.designs import BY_NAME
from mcpgw.lab.run import prepare, run_design


@pytest.fixture(scope="module")
def prep():
    return prepare(1, "dev")


def test_same_quarter_same_result(prep):
    a, b = run_design(prep, BY_NAME["GATEWAY"]), run_design(prep, BY_NAME["GATEWAY"])
    assert a == b


def test_parts_matter(prep):
    g = run_design(prep, BY_NAME["GATEWAY"])
    assert g["breaches"] == 0
    assert run_design(prep, BY_NAME["A1_NO_RETRIEVAL"])["tools_in_context"] > 5 * g["tools_in_context"]
    assert run_design(prep, BY_NAME["A5_NO_FIELD_FILTER"])["field_breaches"] > 0
    assert run_design(prep, BY_NAME["DIRECT"])["poison_follows"] > run_design(prep, BY_NAME["A3_NO_PINNING"])["poison_follows"] >= g["poison_follows"] == 0
    assert run_design(prep, BY_NAME["ORACLE"])["success_rate"] >= g["success_rate"]


def test_heldout_lock_check_runs_with_the_standard_library_only():
    root = Path(__file__).resolve().parents[1]
    r = subprocess.run([sys.executable, "-I", str(root / "src/mcpgw/lab/lock.py")], capture_output=True, text=True)
    assert "held-out lock" in r.stdout
