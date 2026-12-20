import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export_manifest_check.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_manifest_passes_when_files_exist(tmp_path):
    (tmp_path / "outputs").mkdir()
    (tmp_path / "outputs" / "hero.png").write_bytes(b"PNGDATA")
    mf = tmp_path / "manifest.toon"
    mf.write_text("title: M\nartifacts[1]{path,format,max_mb,required}:\n  outputs/hero.png,png,2.0,true\n")
    p = run_cli("--manifest", str(mf), "--base-dir", str(tmp_path), "--json")
    assert p.returncode == 0
    assert json.loads(p.stdout)["checked"] == 1

