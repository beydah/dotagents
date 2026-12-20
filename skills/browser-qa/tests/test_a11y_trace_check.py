import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "a11y_trace_check.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_fails_on_unnamed_control(tmp_path):
    tr = tmp_path / "a.toon"
    tr.write_text("focus_traps: 0\nunnamed_controls: 2\nmissing_main_landmark: 0\n")
    assert run_cli("--trace", str(tr), "--json").returncode == 1

