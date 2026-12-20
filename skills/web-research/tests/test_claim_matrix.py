import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "claim_matrix.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_fails_uncited_high_impact(tmp_path):
    m = tmp_path / "c.toon"
    m.write_text('title: C\nclaims[1]{id,impact,claim,sources,confidence}:\n  C1,high,"Zero latency",none,unverified\n')
    assert run_cli("--matrix", str(m), "--json").returncode == 1

