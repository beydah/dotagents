import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "source_ledger.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_rejects_t4_only_ledger(tmp_path):
    f = tmp_path / "l.toon"
    f.write_text('title: L\nsources[1]{id,tier,date,url,takeaway}:\n  S1,T4,2026-10-01,"https://example.org/p","rumor"\n')
    assert run_cli("--ledger", str(f), "--json").returncode == 1

