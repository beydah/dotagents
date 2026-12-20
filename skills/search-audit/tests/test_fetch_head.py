import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "fetch_head.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_status_contract_without_source():
    code, out = run()
    assert out["status"] == "fail" and code == 1 and "error" in out


def test_reads_local_head(tmp_path):
    f = tmp_path / "p.html"
    f.write_text('<html lang="en"><head><title>Widgets</title><meta name="description" content="d">'
                 '<meta name="viewport" content="w"><link rel="canonical" href="https://a.test/"></head>'
                 '<body><h1>x</h1></body></html>', encoding="utf-8")
    code, out = run("--source", str(f))
    assert code == 0 and out["status"] == "ok" and out["title"] == "Widgets" and out["h1_count"] == 1


def test_missing_title_fails(tmp_path):
    f = tmp_path / "p.html"
    f.write_text("<html><body></body></html>", encoding="utf-8")
    code, out = run("--source", str(f))
    assert out["status"] == "fail" and "missing_title" in out["issues"]
