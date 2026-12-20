import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "entrypoint_scan.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_finds_python_entrypoint(tmp_path):
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n")
    (tmp_path / "app.py").write_text("if __name__ == '__main__':\n    print('hi')\n")
    p = run_cli("--root", str(tmp_path), "--json")
    assert p.returncode == 0
    data = json.loads(p.stdout)
    assert "pyproject.toml" in data["manifests"]
    assert "app.py" in data["entrypoints"]

