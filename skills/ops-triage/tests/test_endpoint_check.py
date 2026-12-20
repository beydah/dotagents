import json, subprocess, sys
from pathlib import Path
import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "endpoint_check.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_has_status():
    _, out = run("--selftest")
    assert "status" in out


def test_requires_url():
    code, out = run()
    assert code == 1 and out["status"] == "error"


def test_unreachable_url_reports_failure():
    code, out = run("--url", "http://127.0.0.1:9/", "--timeout", "1")
    assert out["status"] in ("fail", "error", "warn")
