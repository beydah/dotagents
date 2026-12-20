import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "report_html.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def module():
    spec = importlib.util.spec_from_file_location("report_html", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_status_contract_missing_args():
    code, out = run()
    assert code == 1 and out["status"] == "error" and "error" in out


def test_renders_findings_toon(tmp_path):
    mod = module()
    data = {"generated": "2026-01-01", "totals": {"high": 1}, "sites": {"a": {"metrics": {"pages": 1, "lcp_p75_ms": 2600},
            "findings": [{"sev": "high", "title": "Horizontal scroll", "pages": ["https://a.test/"], "messages": ["x"], "detail": [], "evidence": []}],
            "actions": ["Fix it"]}}}
    mod.write_data(tmp_path / "findings.toon", data)
    code, out = run("--findings", str(tmp_path / "findings.toon"), "--out", str(tmp_path / "r.html"))
    doc = (tmp_path / "r.html").read_text(encoding="utf-8")
    assert code == 0 and doc.startswith("<!DOCTYPE html>") and "Horizontal scroll" in doc


def test_unreadable_findings_errors(tmp_path):
    bad = tmp_path / "findings.json"
    bad.write_text("{nope", encoding="utf-8")
    code, out = run("--findings", str(bad), "--out", str(tmp_path / "r.html"))
    assert code == 1 and out["status"] == "error"
