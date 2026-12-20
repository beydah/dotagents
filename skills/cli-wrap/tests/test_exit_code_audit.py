import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "exit_code_audit.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_flags_silent_except_pass(tmp_path):
    bad = tmp_path / "s.py"
    bad.write_text("import sys\ntry:\n    1/0\nexcept Exception:\n    pass\nsys.exit(0)\n")
    assert run_cli("--script", str(bad), "--json").returncode == 1

