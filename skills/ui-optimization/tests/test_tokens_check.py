import json, subprocess, sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def run(name, *args):
    p = subprocess.run([sys.executable, str(SCRIPTS / f"{name}.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, (json.loads(p.stdout) if "--json" in args else p.stdout)


def test_selftest():
    code, out = run("tokens_check", "--selftest", "--json")
    assert code == 0 and out["status"] == "ok"


def test_template_passes():
    code, out = run("tokens_check", "--json")
    assert code == 0 and out["status"] == "ok" and not out["missing"]


def test_low_contrast_fails(tmp_path):
    f = tmp_path / "t.json"
    f.write_text(json.dumps({"color": {"bg": "#ffffff", "surface": "#fafafa", "ink": "#bbbbbb", "accent": "#2563eb"}}), encoding="utf-8")
    code, out = run("tokens_check", f, "--json")
    assert code == 1 and out["status"] == "fail" and any("ink" in x for x in out["failures"])


def test_unreadable(tmp_path):
    f = tmp_path / "t.json"
    f.write_text("{", encoding="utf-8")
    code, out = run("tokens_check", f, "--json")
    assert code == 1 and out["status"] == "error"


def test_css_slop_floor_catches_and_passes(tmp_path):
    bad = tmp_path / "bad.css"
    bad.write_text(".btn { width: 100vw; transition: all 0.3s; outline: none; }\n", encoding="utf-8")
    code, out = run("tokens_check", "--css", bad, "--json")
    assert code == 1 and out["status"] == "fail"
    rules = {f["rule"] for f in out["findings"]}
    assert {"transition-all", "viewport-100vw", "focus-visible"} <= rules
    good = tmp_path / "good.css"
    good.write_text(".btn { width: 100%; transition: opacity 0.2s; } .btn:focus-visible { outline: 2px solid #2563eb; }\n", encoding="utf-8")
    code2, out2 = run("tokens_check", "--css", good, "--json")
    assert code2 == 0 and out2["status"] == "ok"
