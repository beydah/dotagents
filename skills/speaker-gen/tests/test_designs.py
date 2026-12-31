"""Contract of the page designs in scripts/designs/."""
import re
from pathlib import Path

import pytest

D = Path(__file__).resolve().parents[1] / "scripts" / "designs"
pytestmark = pytest.mark.static
PAGES = sorted(D.glob("*-*.html"))
ENDS, COVERS = sorted(D.glob("end-*.html")), sorted(D.glob("cover-*.html"))


def test_set_is_complete():
    assert len(ENDS) == 6 and len(COVERS) == 6 and (D / "frame-panel.html").is_file() and (D / ".vendored").is_file()


@pytest.mark.parametrize("f", PAGES, ids=lambda f: f.stem)
def test_page_uses_the_shared_core_and_nothing_from_the_web(f):
    t = f.read_text(encoding="utf-8")
    assert 'href="shared.css"' in t and 'src="shared.js"' in t and re.search(r"<title>.{20,}</title>", t)
    assert not re.search(r"https?://(?!www\.w3\.org)", t)


@pytest.mark.parametrize("f", ENDS, ids=lambda f: f.stem)
def test_end_card_is_a_function_of_time(f):
    t = f.read_text(encoding="utf-8")
    assert "endCard(t =>" in t and not re.search(r"@keyframes|animation:|transition:|Math\.random|Date\(|setTimeout|setInterval", t)
    for part in ("head", "cta", "logo", "mark", "glow", "venue", "address", "day"):
        assert f'id="{part}"' in t or part == "glow", part


@pytest.mark.parametrize("f", COVERS, ids=lambda f: f.stem)
def test_cover_says_what_it_needs(f):
    t = f.read_text(encoding="utf-8")
    assert re.search(r'name="design" content="(cutout|photo|either)"', t) and "cover({" in t and 'class="frame"' in t
    for part in ("name", "lines", "mark", "logo"):
        assert re.search(rf'class="[^"]*\b{part}\b', t), part


@pytest.mark.parametrize("f", PAGES + [D / "shared.css"], ids=lambda f: f.stem)
def test_no_font_name_that_is_a_css_keyword(f):
    assert not re.search(r"(px|/[\d.]+) (serif|sans-serif)\b|font-family:\s*(serif|sans)", f.read_text(encoding="utf-8"), re.I)


def test_fonts_are_there_with_their_licence():
    fonts = re.findall(r"url\((fonts/[^)]+)\)", (D / "shared.css").read_text(encoding="utf-8"))
    assert len(set(fonts)) == 4 and all((D / f).is_file() for f in fonts)
    assert "SIL Open Font License" in (D / "fonts/LICENSE.txt").read_text(encoding="utf-8")


def test_no_brand_text_in_the_designs():
    for f in [*PAGES, D / "shared.js", D / "shared.css"]:
        t = f.read_text(encoding="utf-8")
        assert not re.search(r"(?:src|href)=\"[^\"]*(?:logo|arma)[^\"]*\.(?:svg|png|webp)", t), f.name
