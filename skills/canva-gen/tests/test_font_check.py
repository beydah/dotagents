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


def test_selftest():
    assert run("font_check.py", "--selftest") == (0, {"status": "ok"})


def test_unsafe_font_names_a_safe_replacement():
    code, out = run("font_check.py", "--font", "Lilita One", "--json")
    row = out["fonts"][0]
    assert code == 1 and row["verdict"] == "unsafe" and "ş" in row["missing"]
    assert run("font_check.py", "--font", row["use_instead"], "--json")[1]["status"] == "ok"


def test_unknown_font_is_not_called_safe():
    code, out = run("font_check.py", "--font", "Canva Sans", "--json")
    assert code == 0 and out["status"] == "warn" and out["fonts"][0]["verdict"] == "unknown"


def test_table_is_consistent():
    sys.path.insert(0, str(SKILL / "scripts"))
    import font_check
    table = font_check.load_table()
    safe = {r["font"]: r["lira"] for r in table["safe"]}
    unsafe = {r["font"] for r in table["unsafe"]}
    assert len(safe) == 125 and len(unsafe) == 28 and not unsafe & set(safe)
    for row in table["pairings"]:
        assert safe[row["heading"]] == "yes" and safe[row["body"]] == "yes"
    assert all(safe[r["use_instead"]] == "yes" for r in table["unsafe"])


def test_cmap_reader_finds_missing_letters(tmp_path):
    import struct
    codes = sorted(ord(c) for c in "abcğĞıçÇöÖüÜ")  # no ş, Ş, İ
    groups = b"".join(struct.pack(">III", c, c, i + 1) for i, c in enumerate(codes))
    table = struct.pack(">HHIII", 12, 0, 16 + len(groups), 0, len(codes)) + groups
    cmap = struct.pack(">HHHHI", 0, 1, 3, 10, 12) + table
    font = b"\x00\x01\x00\x00" + struct.pack(">HHHH", 1, 0, 0, 0) + struct.pack(">4sIII", b"cmap", 0, 28, len(cmap)) + cmap
    f = tmp_path / "x.ttf"
    f.write_bytes(font)
    code, out = run("font_check.py", "--file", f, "--json")
    assert code == 1 and set(out["fonts"][0]["missing"]) == set("şŞİ")


def test_not_a_font_fails(tmp_path):
    f = tmp_path / "x.ttf"
    f.write_bytes(b"hello world, not a font")
    code, out = run("font_check.py", "--file", f, "--json")
    assert code == 1 and "error" in out


def test_pairs_use_no_font_the_edit_tool_could_not_find():
    sys.path.insert(0, str(SKILL / "scripts"))
    import font_check
    table = font_check.load_table()
    gone = {r["font"] for r in table["finder"] if r["result"] == "not_found"}
    assert gone and not gone & {p[k] for p in table["pairings"] for k in ("heading", "body")}


def test_fonts_already_seen_in_canva_are_marked():
    out = run("font_check.py", "--font", "Fraunces", "--font", "Nunito", "--json")[1]["fonts"]
    assert [f["in_canva"] for f in out] == ["found", "not_found"]
    assert run("font_check.py", "--font", "Poppins", "--json")[1]["fonts"][0]["in_canva"] == "not_tried"
