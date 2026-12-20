import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "browser_audit.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def module():
    spec = importlib.util.spec_from_file_location("browser_audit", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_status_contract_missing_args():
    code, out = run()
    assert code == 1 and out["status"] == "error" and "error" in out


def test_layout_and_perf_rules():
    mod = module()
    assert [i["type"] for i in mod.perf_issues({"lcp_ms": 4500, "cls": 0.3, "ttfb_ms": 100, "weight_kb": 100})] == ["perf-lcp", "perf-cls"]
    assert mod.own("https://cdn.example.com/a.js", "www.example.com")


def test_bad_selection_file_errors(tmp_path):
    bad = tmp_path / "selection.toon"
    bad.write_text("sites:\n  a: [oops\n", encoding="utf-8")
    code, out = run("--selection", str(bad), "--out-dir", str(tmp_path))
    assert code == 1 and out["status"] == "error" and "selection" in out["error"]
