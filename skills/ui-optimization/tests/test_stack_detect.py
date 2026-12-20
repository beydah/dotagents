import json, subprocess, sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def run(name, *args):
    p = subprocess.run([sys.executable, str(SCRIPTS / f"{name}.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, (json.loads(p.stdout) if "--json" in args else p.stdout)


def test_selftest():
    code, out = run("stack_detect", "--selftest", "--json")
    assert code == 0 and out["status"] == "ok"


def test_json_contract(tmp_path):
    code, out = run("stack_detect", "--root", tmp_path, "--json")
    assert code == 0 and out["status"] == "ok" and out["gate"] == "html"


def test_react_tailwind(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"dependencies": {"react": "19", "cmdk": "1"}}), encoding="utf-8")
    (tmp_path / "tailwind.config.js").write_text("", encoding="utf-8")
    (tmp_path / "components.json").write_text("{}", encoding="utf-8")
    code, out = run("stack_detect", "--root", tmp_path, "--json")
    assert out["gate"] == "react-tailwind" and out["shadcn"] and "cmdk" in out["installed"]


def test_missing_root(tmp_path):
    code, out = run("stack_detect", "--root", tmp_path / "nope", "--json")
    assert code == 1 and out["status"] == "error"
