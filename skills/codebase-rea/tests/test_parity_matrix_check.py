import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "parity_matrix_check.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_blocks_p0_partial(tmp_path):
    m = tmp_path / "m.toon"
    m.write_text('title: P\nitems[2]{id,capability,priority,status,proof}:\n  P1,"ok",P0,verified,t.py\n  P2,"gap",P0,partial,none\n')
    p = run_cli("--matrix", str(m), "--json")
    assert p.returncode == 1
    assert len(json.loads(p.stdout)["blockers"]) == 1

