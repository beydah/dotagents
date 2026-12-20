import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def run(name, *args):
    r = subprocess.run([sys.executable, str(SCRIPTS / name), *args], capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout)


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod



def test_selftest():
    code, res = run("change_record.py", "--selftest", "--json")
    assert code == 0 and res["status"] == "ok"


def test_default_backup_folder_is_outputs():
    mod = load("change_record")
    assert mod.DEFAULT_OUT.parts[-2:] == ("outputs", "backups")


def test_backup_from_file_writes_copy(tmp_path):
    src = tmp_path / "live.php"; src.write_text("<?php echo 1;\n", encoding="utf-8")
    code, res = run("change_record.py", "backup", "--from-file", str(src), "--label", "t1", "--out", str(tmp_path / "b"),
                    "--write", "--json")
    assert code == 0 and res["status"] == "ok" and len(res["sha256"]) == 64
    assert any((tmp_path / "b").rglob("*"))


def test_backup_without_source_errors(tmp_path):
    code, res = run("change_record.py", "backup", "--label", "t", "--out", str(tmp_path), "--json")
    assert code == 1 and res["status"] == "error"
