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


def test_estimate_does_not_lower_score_and_base_flags_regression(tmp_path):
    old, new = tmp_path / "old.json", tmp_path / "new.json"
    guess = {"id": "g", "area": "geo", "severity": "high", "basis": "estimate"}
    old.write_text(json.dumps({"findings": [guess]}), encoding="utf-8")
    new.write_text(json.dumps({"findings": [guess, {"id": "s", "area": "seo", "severity": "critical"}]}), encoding="utf-8")
    assert run("--findings", str(old))[1]["scores"]["geo"] == 100
    out = run("--findings", str(new), "--base", str(old))[1]
    assert out["compared"]["regression"] and out["compared"]["new_serious_findings"] == ["s"]


def test_queries_reads_turkish_export_and_names_the_cause(tmp_path):
    before, after = tmp_path / "before.csv", tmp_path / "after.csv"
    head = "Sorgu;Sayfa;T\u0131klamalar;G\u00f6sterimler;Konum\n"
    before.write_text(head + "vize;https://a.test/x;20;400;4,2\nrandevu;https://a.test/y;12;300;3\n", encoding="utf-8")
    after.write_text(head + "vize;https://a.test/x;6;390;4,6\nvize;https://a.test/z;1;200;7,5\nrandevu;https://a.test/y;5;90;9\n", encoding="utf-8")
    code, out = run("--queries", str(before), str(after))
    assert code == 0 and out["status"] == "warn"
    assert {d["page"][-1]: d["cause"] for d in out["lost_clicks"]} == {"x": "click_rate", "y": "visibility"}
    assert out["shared_queries"][0]["query"] == "vize" and out["shared_queries"][0]["pages"][1]["position"] == 7.5
    after.write_text("Sorgu;T\u0131klamalar\nvize;6\n", encoding="utf-8")
    code, out = run("--queries", str(before), str(after))
    assert code == 1 and "column missing" in out["error"]
