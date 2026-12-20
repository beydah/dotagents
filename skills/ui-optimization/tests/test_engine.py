import json, subprocess, sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def run(name, *args):
    p = subprocess.run([sys.executable, str((SCRIPTS / "engine" if name == "engine_check" else SCRIPTS) / f"{name}.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, (json.loads(p.stdout) if "--json" in args else p.stdout)


def test_selftest():
    code, out = run("engine_check", "--selftest", "--json")
    assert code == 0 and out["status"] == "ok"


def test_json_contract():
    code, out = run("engine_check", "--json")
    assert out["status"] in ("ok", "fail") and "version" in out


def test_bundled_engine_complete():
    code, out = run("engine_check", "--json")
    assert code == 0 and out["digests"] >= 1, out["problems"]


def test_empty_dir_fails(tmp_path):
    code, out = run("engine_check", "--dir", tmp_path, "--json")
    assert code == 1 and "missing VERSION" in out["problems"]
