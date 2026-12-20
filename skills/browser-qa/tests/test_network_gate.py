import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "network_gate.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_fails_on_500_and_honors_allow(tmp_path):
    log = tmp_path / "n.json"
    log.write_text(json.dumps([{"url": "/api/me", "status": 401}, {"url": "/api/ok", "status": 200}]))
    assert run_cli("--log", str(log), "--json").returncode == 1
    assert run_cli("--log", str(log), "--allow-status", "401", "--json").returncode == 0

