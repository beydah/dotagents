import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "cwv_budget_check.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_grades_cwv_thresholds(tmp_path):
    m = tmp_path / "m.toon"
    m.write_text("lcp_ms: 4800\ninp_ms: 120\ncls: 0.05\nttfb_ms: 300\n")
    assert run_cli("--metrics", str(m), "--json").returncode == 1

