import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "blender_probe.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_probe_missing_binary():
    p = run_cli("--binary", "definitely-not-a-blender-binary-xyz", "--json")
    assert p.returncode == 0
    data = json.loads(p.stdout)
    assert data["installed"] is False

