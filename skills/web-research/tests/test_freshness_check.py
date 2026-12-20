import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "freshness_check.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_flags_stale_source(tmp_path):
    f = tmp_path / "l.toon"
    f.write_text('title: L\nsources[1]{id,tier,date,url,takeaway}:\n  S1,T1,2024-01-01,"https://example.org/p","old"\n')
    p = run_cli("--ledger", str(f), "--max-age-days", "90", "--as-of", "2026-12-20", "--json")
    assert p.returncode == 0
    assert json.loads(p.stdout)["status"] == "warn"

