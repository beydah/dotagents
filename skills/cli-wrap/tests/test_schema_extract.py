import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "schema_extract.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_extracts_flags_from_cli(tmp_path):
    c = tmp_path / "c.py"
    c.write_text('import argparse\nap = argparse.ArgumentParser()\nap.add_argument("--dry-run", action="store_true", help="preview")\n')
    p = run_cli("--script", str(c), "--json")
    assert p.returncode == 0
    data = json.loads(p.stdout)
    assert data["flag_count"] == 1
    assert "--dry-run" in data["flags"][0]["flags"]

