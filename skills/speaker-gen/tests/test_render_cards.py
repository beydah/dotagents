"""Numbers and rules of render_cards.py; one real cover when a browser is available."""
import sys
from pathlib import Path

import pytest

S = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(S))
import render_cards as rc  # noqa: E402

pytestmark = pytest.mark.static


def test_selftest():
    assert rc.selftest()["status"] == "ok"


def test_exposures_grow_with_speed_and_stop():
    n = [rc.exposures(px) for px in (0, 1, 5, 20, 60, 500, 5000)]
    assert n[0] == n[1] == 1 and n == sorted(n) and n[-1] == n[-2] <= 16


def test_work_is_shared_without_losing_a_frame():
    counts = [1] * 50 + [14] * 10 + [3] * 40
    q = rc.chunks(counts)
    assert sorted(n for c in q for n, _ in c) == list(range(100))
    assert all(counts[n] == k for c in q for n, k in c)
    loads = [sum(k for _, k in c) for c in q]
    assert loads == sorted(loads, reverse=True) and max(loads) <= 12 + 14


def test_browsers_respect_memory_and_processors():
    assert rc.browsers(64, 32) == 8 and rc.browsers(64, 8) == 4 and rc.browsers(1, 32) == 2 and rc.browsers(3.3, 16) == 5


def test_safe_area_lies_inside_every_crop():
    left, top, right, bottom = rc.SAFE
    assert top >= rc.SQUARE[0] and bottom <= rc.SQUARE[1] and left >= 0 and right <= rc.W and rc.SQUARE[1] - rc.SQUARE[0] == rc.W


def test_design_fits_only_with_its_material():
    cut, photo = dict(cover=dict(person={"src": ""}, photo={"src": ""})), dict(cover=dict(photo={"src": ""}))
    names = lambda c: {d["name"] for d in rc.designs() if d["kind"] == "cover" and rc.fits(d, c)}
    assert names(photo) == {"poster", "arch"} and len(names(cut)) == 6


def card(tmp_path, title):
    Image, Draw = pytest.importorskip("PIL.Image"), pytest.importorskip("PIL.ImageDraw")
    f = tmp_path / "p.png"
    im = Image.new("RGB", (1080, 1920), "#cfd8dc")
    d = Draw.Draw(im)
    d.ellipse((400, 560, 680, 920), fill="#c98f6b")
    d.rectangle((240, 960, 840, 1920), fill="#263238")
    im.save(f)
    p = dict(src=f.as_uri(), size=[1080, 1920], face=[430, 600, 650, 880])
    return dict(colors=dict(main="#1F294F", accent="#A8C5E8"), logo="", mark="", cover=dict(title=title, name="Ada Example", lines=["Open Day", "in May"], photo=p))


def test_real_cover(tmp_path):
    api = pytest.importorskip("playwright.sync_api")
    try:
        r = rc.cover(card(tmp_path, ["Example", "School"]), "poster", tmp_path / "c.jpg")
    except api.Error as e:
        pytest.skip(f"no browser: {str(e)[:60]}")
    from PIL import Image
    assert r["status"] == "ok", r["problems"]
    assert Image.open(r["out"]).size == (1080, 1920) and Image.open(r["square"]).size == (1080, 1080)
    assert rc.SQUARE[0] < r["face"][1] and r["face"][3] < rc.SQUARE[1]
