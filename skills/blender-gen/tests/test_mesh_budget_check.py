import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "mesh_budget_check.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_exceeds_web_glb_budget():
    p = run_cli("--profile", "web_glb", "--tris", "80000", "--objects", "10", "--json")
    assert p.returncode == 1
    assert json.loads(p.stdout)["status"] == "fail"

