import json, subprocess, sys
from pathlib import Path
import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "evidence_commands.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_has_status():
    _, out = run("--selftest")
    assert "status" in out


def test_profile_commands():
    code, out = run("--since", "2026-12-20T09:00:00Z", "--until", "2026-12-20T10:00:00Z", "--profile", "base,docker")
    assert code == 0 and out["commands"]


def test_requires_window():
    code, out = run("--profile", "base")
    assert code == 1 and out["status"] == "error"
