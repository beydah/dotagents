import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "spell_check.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def module():
    spec = importlib.util.spec_from_file_location("spell_check", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_status_contract_missing_args():
    code, out = run()
    assert code == 1 and out["status"] == "error" and "error" in out


def test_finds_candidates_and_writes_toon(tmp_path):
    (tmp_path / "t.txt").write_text("Welcome to the the site. Lorem ipsum. Recieve news.", encoding="utf-8")
    (tmp_path / "probe.jsonl").write_text(json.dumps({"site": "a", "url": "https://a.test/", "text_file": "t.txt"}), encoding="utf-8")
    out_file = tmp_path / "spell.toon"
    code, out = run("--probe", str(tmp_path / "probe.jsonl"), "--out", str(out_file))
    assert code == 0 and out["candidates"] >= 2
    data = module().read_data(out_file)
    assert {c["rule"] for c in data["sites"]["a"]} >= {"repeat", "placeholder"}


def test_missing_probe_file_errors(tmp_path):
    code, out = run("--probe", str(tmp_path / "nope.jsonl"), "--out", str(tmp_path / "s.toon"))
    assert code == 1 and out["status"] == "error"
