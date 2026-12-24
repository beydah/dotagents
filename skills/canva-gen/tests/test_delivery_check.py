import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]


def run(script, *args):
    p = subprocess.run([sys.executable, str(SKILL / "scripts" / script), *map(str, args)], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def deliver(tmp_path, **data):
    code, out = run("delivery_check.py", "--input", write(tmp_path / "d.json", data), "--json")
    return code, out, [f["rule"] for f in out["findings"]]


def png(path, w, h):
    sys.path.insert(0, str(SKILL / "scripts"))
    import delivery_check
    delivery_check._png(path, w, h)


def test_selftest():
    assert run("delivery_check.py", "--selftest") == (0, {"status": "ok"})


def test_file_checks(tmp_path):
    png(tmp_path / "ok.png", 108, 135)
    png(tmp_path / "square.png", 120, 120)
    (tmp_path / "fake.png").write_bytes(b"<html>login</html>")
    code, _, rules = deliver(tmp_path, width=108, height=135, files=[{"path": n} for n in ("ok.png", "square.png", "fake.png", "none.png")])
    assert code == 1 and rules == ["wrong_ratio", "file_type", "file_missing"]


def test_jpg_size():
    sys.path.insert(0, str(SKILL / "scripts"))
    import delivery_check
    data = b"\xff\xd8\xff\xe0\x00\x04\x00\x00\xff\xc0\x00\x11\x08\x05\x46\x04\x38\x03" + b"\0" * 12
    assert delivery_check.image_size(data) == ("jpg", 1080, 1350)


def test_pro_content_rules(tmp_path):
    photo = {"name": "foto", "licence": "pro", "unedited": True, "pixels": 2_000_000}
    assert deliver(tmp_path, uses=["social"], elements=[photo])[0] == 0
    assert deliver(tmp_path, uses=["standalone"], elements=[photo])[2] == ["pro_standalone"]
    assert deliver(tmp_path, uses=["website"], elements=[photo])[2] == ["pro_web_size"]
    assert deliver(tmp_path, uses=["website"], elements=[{**photo, "pixels": 480_000}])[0] == 0


def test_logo_editorial_and_unknown(tmp_path):
    code, _, rules = deliver(tmp_path, uses=["logo", "ad"], elements=[{"name": "a", "licence": "free"}, {"name": "b", "licence": "editorial"}, {"name": "c"}])
    assert code == 1 and rules == ["trademark", "editorial_only", "trademark", "licence_unknown"]


def test_image_origin_is_recorded(tmp_path):
    photo = {"name": "foto", "licence": "ai"}
    assert deliver(tmp_path, uses=["social"], elements=[photo])[2] == ["origin_missing"]
    assert deliver(tmp_path, uses=["social"], elements=[{**photo, "origin": "Canva generate-image, 2026-12-23"}])[2] == []
    assert deliver(tmp_path, uses=["social"], elements=[{"name": "logo", "licence": "own"}])[2] == []


def test_files_must_match_the_brief_next_to_the_record(tmp_path):
    png(tmp_path / "p1.png", 112, 79)
    write(tmp_path / "brief.json", {"width": 79, "height": 112, "pages": 2})
    code, _, rules = deliver(tmp_path, width=112, height=79, files=[{"path": "p1.png", "page": 1}])
    assert code == 1 and rules == ["size_not_in_brief", "page_not_exported"]


def test_signed_links_are_not_kept(tmp_path):
    code, _, rules = deliver(tmp_path, design_url="https://export-download.canva.com/x.png?X-Amz-Signature=abc")
    assert code == 1 and rules == ["signed_url"]


def test_missing_file_says_where_it_looked(tmp_path):
    out = deliver(tmp_path, files=[{"path": "none.png"}])[1]
    assert "record's folder" in out["findings"][0]["detail"]


GOOD = {"w_mm": 210.0, "h_mm": 297.0, "bleed_mm": 3.0, "loose_fonts": [], "min_pt": 9.4, "min_dpi": 403}


def pdf_rules(facts, **record):
    sys.path.insert(0, str(SKILL / "scripts"))
    import delivery_check
    record = {"width": 794, "height": 1123, "uses": ["print"], **record}
    return [f["rule"] for f in delivery_check.check_pdf("a.pdf", facts, record)]


def test_print_pdf_rules():
    assert pdf_rules([GOOD, GOOD], pages=2) == []
    assert pdf_rules([GOOD, {**GOOD, "w_mm": 297.0, "h_mm": 420.0}]) == ["pdf_sizes_differ"]
    assert pdf_rules([{**GOOD, "w_mm": 297.0, "h_mm": 210.0}]) == ["pdf_ratio"]
    assert pdf_rules([GOOD], pages=2) == ["pdf_page_count"]
    assert pdf_rules([{**GOOD, "min_dpi": 120}]) == ["low_dpi"]
    assert pdf_rules([{**GOOD, "loose_fonts": ["Arial"], "min_pt": 5.5, "bleed_mm": 0}]) == ["font_not_embedded", "tiny_text", "no_bleed"]
    assert pdf_rules([{**GOOD, "bleed_mm": 0}], uses=["social"]) == []


def test_print_needs_a_pdf(tmp_path):
    png(tmp_path / "p.png", 79, 112)
    assert "print_without_pdf" in deliver(tmp_path, uses=["print"], files=[{"path": "p.png"}])[2]


def test_real_pdf_is_measured(tmp_path):
    fitz = pytest.importorskip("pymupdf")
    png(tmp_path / "small.png", 100, 100)
    doc = fitz.open()
    page = doc.new_page(width=595.5, height=842.25)
    page.insert_text((72, 72), "Metin", fontsize=6)
    page.insert_image(fitz.Rect(72, 100, 360, 388), filename=str(tmp_path / "small.png"))
    doc.save(tmp_path / "a.pdf")
    _, out, rules = deliver(tmp_path, width=794, height=1123, uses=["print"], files=[{"path": "a.pdf"}])
    assert {"low_dpi", "tiny_text", "no_bleed"} <= set(rules)
    assert out["pdf"][0]["w_mm"] == 210.1 and out["pdf"][0]["min_dpi"] == 25
