import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "auth_scope_check.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_flags_secret_cli_flag(tmp_path):
    bad = tmp_path / "a.py"
    bad.write_text('import argparse\nap = argparse.ArgumentParser()\nap.add_argument("--api-key")\n')
    assert run_cli("--script", str(bad), "--json").returncode == 1

