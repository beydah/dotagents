import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "citation_verify.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_detects_dangling_citation(tmp_path):
    doc = tmp_path / "b.md"
    doc.write_text("Recommendation based on [S1] and [S9]. Caveats apply.\n")
    led = tmp_path / "l.toon"
    led.write_text('title: L\nsources[1]{id,tier,date,url,takeaway}:\n  S1,T1,2026-10-01,"https://example.org/p","ok"\n')
    p = run_cli("--doc", str(doc), "--ledger", str(led), "--json")
    assert p.returncode == 1
    assert any("S9" in i for i in json.loads(p.stdout)["issues"])

