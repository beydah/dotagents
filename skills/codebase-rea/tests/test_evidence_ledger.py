import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "evidence_ledger.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_verifies_valid_and_missing_citations(tmp_path):
    (tmp_path / "mod.py").write_text("x = 1\ny = 2\n")
    good = tmp_path / "good.toon"
    good.write_text('title: L\nclaims[1]{id,claim,path,line,kind}:\n  C1,"ok",mod.py,2,observed\n')
    assert run_cli("--ledger", str(good), "--root", str(tmp_path), "--json").returncode == 0
    bad = tmp_path / "bad.toon"
    bad.write_text('title: L\nclaims[1]{id,claim,path,line,kind}:\n  C1,"missing",nope.py,1,observed\n')
    assert run_cli("--ledger", str(bad), "--root", str(tmp_path), "--json").returncode == 1

