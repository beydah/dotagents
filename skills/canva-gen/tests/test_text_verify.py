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


def verify(tmp_path, wanted, shown, pages=1, language="tr"):
    b = write(tmp_path / "b.json", {"pages": pages, "language": language, "exact_text": [{"page": p, "text": t} for p, t in wanted]})
    d = write(tmp_path / "d.json", {"pages": [{"page": p, "text": t} for p, t in shown]})
    code, out = run("text_verify.py", "--brief", b, "--design", d, "--json")
    return code, out, [f["rule"] for f in out.get("findings", [])]


def test_selftest():
    assert run("text_verify.py", "--selftest") == (0, {"status": "ok"})


def test_line_breaks_and_turkish_capitals_are_fine(tmp_path):
    code, out, rules = verify(tmp_path, [(1, "İngiltere'de ışıl ışıl bir yaz")], [(1, "İNGİLTERE’DE IŞIL\nIŞIL  BİR YAZ")])
    assert code == 0 and out["status"] == "ok" and rules == []


def test_lost_letters_fail(tmp_path):
    code, _, rules = verify(tmp_path, [(1, "Şimdi başvur")], [(1, "Simdi basvur")])
    assert code == 1 and rules == ["turkish_letters_lost"]


def test_dropped_line_break_is_only_a_warning(tmp_path):
    code, out, rules = verify(tmp_path, [(1, "Yaz kampı kayıtları başladı"), (1, "Şimdi başvur")],
                              [(1, "Yaz kampıkayıtları başladı\nŞimdi başvur")])
    assert code == 0 and out["status"] == "warn" and rules == ["check_spacing"]


def test_wrong_dotted_capital_is_flagged(tmp_path):
    code, out, rules = verify(tmp_path, [(1, "Bilgi al")], [(1, "BILGI AL")])
    assert code == 0 and out["status"] == "warn" and rules == ["check_dotted_i"]


def test_changed_date_and_invented_text(tmp_path):
    code, _, rules = verify(tmp_path, [(1, "Son başvuru tarihi 15 Nisan 2027")],
                            [(1, "Son başvuru tarihi 16 Nisan 2027 Binlerce mutlu öğrenci")])
    assert code == 1 and rules == ["altered", "extra_text"]


def test_missing_page_placeholder_and_box(tmp_path):
    code, _, rules = verify(tmp_path, [(1, "Merhaba"), (2, "Görüşürüz")], [(1, "Merhaba lorem ipsum \u25a1")], pages=2)
    assert code == 1 and {"missing", "placeholder", "broken_character", "page_count"} <= set(rules)


def options_check(tmp_path, shown):
    b = write(tmp_path / "b.json", {"pages": 2, "exact_text": [{"page": 1, "text": "Yaz kampı"}, {"page": 1, "text": "2.600 GBP"}],
                                    "options": [{"page": 1, "name": "A"}, {"page": 2, "name": "B"}]})
    d = write(tmp_path / "d.json", {"pages": [{"page": p, "text": t} for p, t in shown]})
    return run("text_verify.py", "--brief", b, "--design", d, "--json")


def test_every_option_must_carry_all_the_text(tmp_path):
    code, out = options_check(tmp_path, [(1, "Yaz kampı 2.600 GBP"), (2, "2.600 GBP\nYaz kampı")])
    assert code == 0 and out["status"] == "ok" and out["checked"] == 4
    code, out = options_check(tmp_path, [(1, "Yaz kampı 2.600 GBP"), (2, "Yaz kampı")])
    assert code == 1 and [(f["rule"], f["page"]) for f in out["findings"]] == [("missing", 2)]


def test_missing_option_page(tmp_path):
    code, out = options_check(tmp_path, [(1, "Yaz kampı 2.600 GBP")])
    assert code == 1 and "page_count" in [f["rule"] for f in out["findings"]]


def test_text_is_read_from_the_pdf_and_saved(tmp_path):
    fitz = pytest.importorskip("pymupdf")
    doc = fitz.open()
    doc.new_page().insert_text((72, 72), "Yaz program 2027")
    doc.save(tmp_path / "a.pdf")
    b = write(tmp_path / "b.json", {"pages": 1, "exact_text": [{"page": 1, "text": "Yaz program 2027"}]})
    code, out = run("text_verify.py", "--brief", b, "--pdf", tmp_path / "a.pdf", "--write", tmp_path / "read.json", "--json")
    assert code == 0 and out["status"] == "ok" and out["source"] == "pdf"
    assert "Yaz program 2027" in json.loads((tmp_path / "read.json").read_text(encoding="utf-8"))["pages"][0]["text"]
