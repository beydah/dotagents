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
