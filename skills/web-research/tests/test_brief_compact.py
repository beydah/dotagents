import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "brief_compact.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_brief_requires_recommendation_and_caveats(tmp_path):
    ok = tmp_path / "ok.md"
    ok.write_text("Recommendation: adopt tool A. Caveats: check quota limits.\n")
    assert run_cli("--doc", str(ok), "--json").returncode == 0
    bad = tmp_path / "bad.md"
    bad.write_text("Just notes without a decision.\n")
    assert run_cli("--doc", str(bad), "--json").returncode == 1

