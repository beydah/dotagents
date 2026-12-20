import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "viewport_matrix.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_requires_all_three_breakpoints(tmp_path):
    ok = tmp_path / "ok.toon"
    ok.write_text("title: P\nviewports[3]{label,width,height}:\n  m,375,812\n  t,768,1024\n  d,1440,900\n")
    assert run_cli("--plan", str(ok), "--json").returncode == 0
    bad = tmp_path / "bad.toon"
    bad.write_text("title: P\nviewports[1]{label,width,height}:\n  d,1440,900\n")
    assert run_cli("--plan", str(bad), "--json").returncode == 1

