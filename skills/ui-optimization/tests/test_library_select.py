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


def project(tmp_path, deps, files=()):
    (tmp_path / "package.json").write_text(json.dumps({"dependencies": deps}), encoding="utf-8")
    for name, text in dict(files).items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    return tmp_path


def test_stack_from_root(tmp_path):
    root = project(tmp_path, {"react": "19", "cmdk": "1"}, {"tailwind.config.js": "", "components.json": "{}"})
    code, out = run("library_select", "--root", root, "--needs", "command", "--json")
    assert out["stack"]["gate"] == "react-tailwind" and out["stack"]["shadcn"] and len(out["picks"]) == 5
    act = {p["library"]: p["action"] for p in out["picks"]}
    assert act["cmdk"] == "use-installed" and act["shadcn/ui"] == "use-installed"


def test_existing_component_beats_the_library(tmp_path):
    root = project(tmp_path, {"react": "19"}, {"src/ortak/Bildirim.jsx": "export default function Bildirim() { return <div role='status' />; }\n"})
    code, out = run("library_select", "--root", root, "--needs", "toasts", "--json")
    sonner = next(p for p in out["picks"] if p["library"] == "Sonner")
    assert sonner["action"] == "reuse" and "src/ortak/Bildirim.jsx" in sonner["existing"]


def test_everyday_words_and_irrelevant_picks(tmp_path):
    root = project(tmp_path, {"react": "19"})
    code, out = run("library_select", "--root", root, "--needs", "toast", "date", "--surface", "operate", "--json")
    act = {p["library"]: p["action"] for p in out["picks"]}
    assert code == 0 and act["Sonner"] == "add"
    assert all(a == "pattern" for lib, a in act.items() if lib in ("cmdk", "NumberFlow", "Vaul"))


def test_plain_html_and_missing_root(tmp_path):
    code, out = run("library_select", "--root", tmp_path, "--json")
    assert code == 0 and out["stack"]["gate"] == "html" and not any(p["action"] == "add" and p["library"] != "NumberFlow" for p in out["picks"])
    assert run("library_select", "--root", tmp_path / "nope", "--json")[0] == 1
