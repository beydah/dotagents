import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "camera_frame_check.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_framing_pass_and_crop_fail():
    ok = run_cli("--focal-mm", "65", "--distance-m", "1.1", "--subject-h-m", "0.3", "--json")
    assert ok.returncode == 0
    assert json.loads(ok.stdout)["status"] == "pass"
    bad = run_cli("--focal-mm", "85", "--distance-m", "0.25", "--subject-h-m", "0.4", "--json")
    assert bad.returncode == 1

