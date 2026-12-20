import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "http_probe.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def module():
    spec = importlib.util.spec_from_file_location("http_probe", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_status_contract_missing_args():
    code, out = run()
    assert code == 1 and out["status"] == "error" and "error" in out


def test_probe_reads_toon_selection_and_flags_soft404(tmp_path):
    mod = module()
    sel = mod.read_data(SKILL / "templates" / "selection.toon")
    pages = {"https://www.example.com/": {"status": 200, "ms": 50, "body": "<html lang=en><title>Home</title><body><h1>Hi</h1>" + "word " * 80 + "</body></html>"},
             "https://www.example.com/about/": {"status": 200, "ms": 50, "body": "<title>Page not found</title><body>" + "x " * 100 + "</body>"}}
    res = mod.run(sel, tmp_path, fetch=lambda u: pages[u], sleep=lambda s: None)
    rows = [json.loads(x) for x in (tmp_path / "probe.jsonl").read_text(encoding="utf-8").splitlines()]
    assert res["pages"] == 2 and any(i["type"] == "soft404" for i in rows[1]["issues"])


def test_rate_limit_blocks_run(tmp_path):
    mod = module()
    sel = mod.read_data(SKILL / "templates" / "selection.toon")
    res = mod.run(sel, tmp_path, fetch=lambda u: {"status": 429, "ms": 1, "body": ""}, sleep=lambda s: None)
    assert res["status"] == "blocked"
