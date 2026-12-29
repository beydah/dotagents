import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "jsonld_extract.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_status_contract_without_source():
    code, out = run()
    assert out["status"] == "fail" and code == 1 and "error" in out


def test_extracts_types(tmp_path):
    f = tmp_path / "p.html"
    f.write_text('<script type="application/ld+json">{"@context":"https://schema.org","@type":"Organization",'
                 '"name":"A","url":"https://a.test/"}</script>', encoding="utf-8")
    code, out = run("--source", str(f))
    assert out["blocks"] == 1 and "Organization" in out["types"]


def test_broken_jsonld_fails(tmp_path):
    f = tmp_path / "p.html"
    f.write_text('<script type="application/ld+json">{bad</script>', encoding="utf-8")
    code, out = run("--source", str(f))
    assert out["status"] == "fail" and code == 1


def test_visible_finds_hidden_answer_wrong_date_and_second_faq(tmp_path):
    block = ('<script type="application/ld+json">{"@context":"https://schema.org","@type":"FAQPage","dateModified":"2026-05-02",'
             '"mainEntity":[{"@type":"Question","name":"Vize gerekir mi?","acceptedAnswer":{"@type":"Answer","text":"Evet, gerekir."}}]}</script>')
    good, bad = tmp_path / "good.html", tmp_path / "bad.html"
    good.write_text(block + "<h3>Vize gerekir mi?</h3><p>Evet,&nbsp;gerekir.</p><p>Son g\u00fcncelleme: 2 May\u0131s 2026</p>", encoding="utf-8")
    bad.write_text(block * 2 + "<h3>Vize gerekir mi?</h3><p>Hay\u0131r.</p><p>Son g\u00fcncelleme: 1 Nisan 2026</p>", encoding="utf-8")
    assert run("--source", str(good), "--visible")[1]["visible"] == []
    out = run("--source", str(bad), "--visible")[1]
    assert out["status"] == "warn"
    assert {x["issue"] for x in out["visible"]} == {"faq_answer_not_visible", "date_mismatch", "duplicate_type"}
