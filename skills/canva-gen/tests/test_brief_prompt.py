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


def brief(**changes):
    base = {"design_type": "social", "format": "Instagram post (4:5)", "goal": "Kayıt almak", "pages": 1, "language": "tr",
            "headline": "Yaz okulu kayıtları başladı", "sources_checked": True,
            "exact_text": [{"page": 1, "role": "headline", "text": "Yaz okulu kayıtları başladı"},
                           {"page": 1, "role": "cta", "text": "Şimdi başvur"}],
            "fonts": {"heading": "Montserrat", "body": "Inter"}, "palette": {"text": "#161C2E", "background": "#FFFFFF"}}
    return {**base, **changes}


def check(tmp_path, **changes):
    return run("brief_prompt.py", "--input", write(tmp_path / "b.json", brief(**changes)), "--json")


def test_selftest():
    assert run("brief_prompt.py", "--selftest") == (0, {"status": "ok"})


def test_good_brief_prints_exact_text(tmp_path):
    code, out = check(tmp_path)
    assert code == 0 and out["status"] == "ok"
    assert '"Yaz okulu kayıtları başladı"' in out["prompt"] and "Montserrat" in out["prompt"]


def test_unsafe_font_stops_generation(tmp_path):
    code, out = check(tmp_path, fonts={"heading": "Permanent Marker", "body": "Inter"})
    assert code == 1 and out["prompt"] == "" and "Caveat Brush" in out["errors"][0]


def test_low_contrast_and_placeholder_fail(tmp_path):
    code, out = check(tmp_path, palette={"text": "#AAAAAA", "background": "#FFFFFF"}, headline="Lorem ipsum",
                      exact_text=[{"page": 1, "role": "headline", "text": "Lorem ipsum"}])
    text = " ".join(out["errors"])
    assert code == 1 and "contrast" in text and "placeholder" in text


def test_warnings_for_lira_and_ascii_turkish(tmp_path):
    rows = [{"page": 1, "role": "headline", "text": "Yaz okulu kayitlari basladi"},
            {"page": 1, "role": "detail", "text": "Ingiltere programi icin son basvuru tarihi 15 Nisan, fiyat 1000 ₺"}]
    code, out = check(tmp_path, exact_text=rows, headline=rows[0]["text"], fonts={"heading": "Bebas Neue", "body": "Inter"})
    text = " ".join(out["warnings"])
    assert code == 0 and "lira" in text and "Turkish letter" in text


def test_logo_line_follows_the_brand_kit(tmp_path):
    """A chosen brand kit brings its logo: the prompt must not forbid it, only invented ones."""
    ban = "Do not add facts, dates, prices, phone numbers, addresses, {}reviews or statistics."
    only = "The only logo allowed is the one in the brand kit; invent no other logo."
    for kit in ({}, {"brand_kit": ""}, {"brand_kit": "  "}):
        lines = check(tmp_path, **kit)[1]["prompt"].splitlines()
        assert ban.format("logos, ") in lines and only not in lines
    lines = check(tmp_path, brand_kit="kAExample")[1]["prompt"].splitlines()
    assert ban.format("") in lines and only in lines


def test_empty_template_is_rejected():
    code, out = run("brief_prompt.py", "--input", SKILL / "templates" / "brief.toon", "--json")
    assert code == 1 and any("goal" in e for e in out["errors"])


def test_look_axes_reach_the_prompt_and_mood_words_are_flagged(tmp_path):
    look = {"shape": "rounded blocks", "light": "soft window light from the left", "edge": "", "detail": "only on the face"}
    code, out = check(tmp_path, look=look)
    assert "Look: shape rounded blocks; light soft window light from the left; detail only on the face." in out["prompt"]
    code, out = check(tmp_path, style="stunning, cinematic, high quality")
    assert any("observable" in w for w in out["warnings"])


def test_multi_page_prompt_locks_the_series(tmp_path):
    pages = [{"page": 1, "role": "headline", "text": "Yaz okulu kayıtları başladı"}, {"page": 2, "role": "detail", "text": "Üç şehir"}]
    assert "same margins" in check(tmp_path, pages=2, exact_text=pages)[1]["prompt"]
    assert "same margins" not in check(tmp_path)[1]["prompt"]
