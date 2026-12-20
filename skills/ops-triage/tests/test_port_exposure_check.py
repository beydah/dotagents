import json, subprocess, sys
from pathlib import Path
import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "port_exposure_check.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_has_status():
    _, out = run("--selftest")
    assert "status" in out


def test_localhost_closed_port():
    code, out = run("--host", "127.0.0.1", "--ports", "9", "--expected", "9", "--timeout", "0.5")
    assert "status" in out


def test_missing_host_errors():
    code, out = run()
    assert out["status"] in ("error", "fail") and code == 1
