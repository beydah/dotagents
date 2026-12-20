import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "wrapper_scaffold_check.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_passes_complete_wrapper_dir(tmp_path):
    (tmp_path / "cli.py").write_text("print('ok')\n")
    (tmp_path / "test_cli.py").write_text("def test_x(): assert True\n")
    (tmp_path / "README.md").write_text("# CLI\n")
    assert run_cli("--dir", str(tmp_path), "--json").returncode == 0

