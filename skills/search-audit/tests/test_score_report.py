import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "score_report.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_status_contract_without_source():
    code, out = run()
    assert out["status"] == "fail" and code == 1 and "error" in out


TEMPLATE = Path(__file__).resolve().parents[1] / "templates" / "findings.toon"


def test_scores_toon_template_and_writes(tmp_path):
    f = tmp_path / "findings.toon"
    f.write_text(TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")
    code, out = run("--findings", str(f), "--write")
    assert code == 0 and out["scores"]["seo"] == 85 and out["written"] == str(f)
    assert "seo: 85" in f.read_text(encoding="utf-8")


def test_invalid_file_fails(tmp_path):
    f = tmp_path / "findings.json"
    f.write_text("{not json", encoding="utf-8")
    code, out = run("--findings", str(f))
    assert out["status"] == "fail" and code == 1
