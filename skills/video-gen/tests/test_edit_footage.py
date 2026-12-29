import json, subprocess, sys
from pathlib import Path
import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "edit_footage.py"


def run(*args):
    r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, json.loads(r.stdout.strip().splitlines()[-1])


def test_selftest():
    code, out = run("--selftest", "--json")
    assert code == 0 and out["status"] == "ok"


def test_status_field_on_karaoke(tmp_path):
    code, out = run("karaoke", SKILL / "templates" / "karaoke-spec.toon", "--out", tmp_path / "k.ass", "--json")
    assert "status" in out


def test_karaoke_from_toon_template(tmp_path):
    out_file = tmp_path / "k.ass"
    code, out = run("karaoke", SKILL / "templates" / "karaoke-spec.toon", "--out", out_file, "--json")
    assert code == 0 and out["status"] == "ok"
    assert "[Events]" in out_file.read_text(encoding="utf-8")


def test_missing_spec(tmp_path):
    code, out = run("karaoke", tmp_path / "none.toon", "--out", tmp_path / "k.ass", "--json")
    assert code != 0 and out["status"] == "error"


def _mod():
    import importlib.util
    spec = importlib.util.spec_from_file_location("ef_caps", SCRIPT); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def test_lines_break_where_a_reader_would():
    m = _mod()
    assert m.split_lines("Burs ve konaklama için bize yazın".split(), len, 20) == ["Burs ve konaklama", "için bize yazın"]
    a, b = m.split_lines("Bu okulda çok iyi bir spor salonu var".split(), len, 24)
    assert a.split()[-1] not in m.LEAN_NEXT and len(a) <= 24 and len(b) <= 24
    assert m.split_lines("kısa".split(), len, 20) == ["kısa"] and m.split_lines(["çokuzunbirkelime" * 3], len, 20) is None


def test_captions_from_a_transcript(tmp_path):
    m = _mod()
    text = "Merhaba , ben okul müdürüyüm . Ankara'da sizinle tanışmak istiyoruz ve sorularınızı yanıtlayacağız !".split()
    words = [{"w": w, "start": 1 + i * .3, "end": 1.25 + i * .3} for i, w in enumerate(text)]
    spec, warn = m.captions(words, {"font_px": 56, "font_file": "missing.ttf"}, offset=-1)
    ev = spec["events"]; lines = [ln for e in ev for ln in e["lines"]]
    assert not any(ln[0] in ".,!?" for ln in lines) and all(len(e["lines"]) <= 2 for e in ev) and "estimated" in warn[0]
    assert all(e["end"] - e["start"] >= .85 or i + 1 < len(ev) for i, e in enumerate(ev))
    assert all(a["end"] <= b["start"] + .05 for a, b in zip(ev, ev[1:]))
    ass, rep = m.build_karaoke(spec)
    assert "Merhaba," in ass and all(r.get("fits", True) for r in rep)


def test_lint_notes_do_not_fail_a_file():
    m = _mod()
    r = m.lint([{"start": 0, "end": 2, "lines": ["Bu okul çok", ", iyi"], "style": "srt", "drawing": False}])
    assert r["status"] == "ok" and {n["rule"] for n in r["notes"]} == {"line_ends_on_small_word", "line_starts_with_punctuation"}
