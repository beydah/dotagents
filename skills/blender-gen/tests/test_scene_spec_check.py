import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "scene_spec_check.py"


def run_cli(*args: str):
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def test_selftest():
    p = run_cli("--selftest", "--json")
    assert p.returncode == 0, p.stderr
    data = json.loads(p.stdout)
    assert data["status"] == "ok"


def test_rejects_bad_engine(tmp_path):
    spec = tmp_path / "bad.toon"
    spec.write_text("mode: code\nprofile: web_glb\nengine: UNKNOWN\nresolution_w: 1920\nresolution_h: 1080\nsubject_height_m: 0.3\n")
    p = run_cli("--spec", str(spec), "--json")
    assert p.returncode == 1
    assert json.loads(p.stdout)["status"] == "fail"

