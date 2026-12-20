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
    code, res = run("snippet_tool.py", "--selftest", "--json")
    assert code == 0 and res["status"] == "ok"


def test_hash_contract(tmp_path):
    f = tmp_path / "a.php"; f.write_text("<?php\necho 1;\n", encoding="utf-8")
    code, res = run("snippet_tool.py", "hash", "--file", str(f), "--strip-php-open", "--json")
    assert code == 0 and res["status"] == "ok" and len(res["sha256"]) == 64


def test_patch_then_apply_reproduces_new(tmp_path):
    base, new = tmp_path / "base.php", tmp_path / "new.php"
    base.write_text("a\nb\nc\n", encoding="utf-8"); new.write_text("a\nB\nc\nd\n", encoding="utf-8")
    _, patch = run("snippet_tool.py", "patch", "--base", str(base), "--new", str(new), "--json")
    pf = tmp_path / "p.json"; pf.write_text(json.dumps(patch), encoding="utf-8")
    code, res = run("snippet_tool.py", "apply", "--base", str(base), "--patch", str(pf), "--json")
    assert code == 0 and res["status"] == "ok"


def test_duplicate_function_is_a_clash(tmp_path):
    for n in ("x", "y"):
        (tmp_path / f"{n}.php").write_text("<?php\nfunction acme_dup() {}\n", encoding="utf-8")
    code, res = run("snippet_tool.py", "clashes", str(tmp_path / "x.php"), str(tmp_path / "y.php"), "--json")
    assert code == 1 and res["status"] == "fail" and res["clashes"]
