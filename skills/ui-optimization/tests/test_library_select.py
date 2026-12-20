import json, subprocess, sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def run(name, *args):
    p = subprocess.run([sys.executable, str(SCRIPTS / f"{name}.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, (json.loads(p.stdout) if "--json" in args else p.stdout)


def test_selftest():
    code, out = run("library_select", "--selftest", "--json")
    assert code == 0 and out["status"] == "ok"


def test_json_contract():
    code, out = run("library_select", "--needs", "toasts", "--json")
    assert code == 0 and out["status"] == "ok" and len(out["picks"]) == 5


def test_guards():
    code, out = run("library_select", "--needs", "primitives", "animated", "drawer", "--mode", "read", "--json")
    libs = [p["library"] for p in out["picks"]]
    assert not {"Radix", "Base UI"} <= set(libs)
    assert sum(lib in ("NumberFlow", "Vaul") for lib in libs) <= 1


def test_unknown_gate():
    code, out = run("library_select", "--gate", "cobol", "--json")
    assert code == 1 and out["status"] == "error"
