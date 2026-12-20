import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "protocol_surface.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_extracts_route_and_env(tmp_path):
    lines = ["import os", '@app.get("/v1/ping")', 'def ping(): return os.getenv("API_TOKEN")']
    (tmp_path / "srv.py").write_text("\n".join(lines) + "\n")
    p = run_cli("--root", str(tmp_path), "--json")
    data = json.loads(p.stdout)
    assert any(r["path"] == "/v1/ping" for r in data["routes"])
    assert "API_TOKEN" in data["env_vars"]

