import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "mobile_manifest_check.py"


def run_cli(*args: str) -> tuple[int, dict]:
    r = subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, json.loads(r.stdout)


def test_selftest_ok():
    code, data = run_cli("--selftest", "--json")
    assert code == 0 and data["status"] == "ok"


def test_help_flag():
    r = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "--json" in r.stdout
