"""Frame scoring and helpers of portrait.py (offline, no models needed)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

S = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(S))
import portrait  # noqa: E402

pytestmark = pytest.mark.static
GOOD = dict(eyes=1, visible=1, smile=1, calm=1, sharp=1, front=1, silent=1)


def test_selftest():
    r = subprocess.run([sys.executable, str(S / "portrait.py"), "--selftest", "--json"], capture_output=True, text=True)
    assert r.returncode == 0 and json.loads(r.stdout)["status"] == "ok"


@pytest.mark.parametrize("part,reason", [("eyes", "eyes closing"), ("smile", "no smile"), ("silent", "mid-word"), ("visible", "eyes covered (glare or shadow)")])
def test_each_weakness_costs_points_and_is_named(part, reason):
    score, why = portrait.frame_score(dict(GOOD, **{part: 0}))
    assert score < 100 and reason in why


def test_closed_eyes_lose_against_everything_else():
    closed = portrait.frame_score(dict(GOOD, eyes=0))[0]
    plain = portrait.frame_score(dict(GOOD, smile=.2, sharp=.3, silent=0))[0]
    assert closed < plain


def test_candidates_are_different_moments():
    rows = [dict(frame=i, score=100 - i) for i in range(60)]
    frames = [r["frame"] for r in portrait.spread(rows, 5)]
    assert frames == [0, 9, 18, 27, 36]


def test_search_grid_covers_the_picture():
    grid = portrait.tiles(540, 960)
    for x, y in ((3, 3), (536, 3), (3, 956), (536, 956), (270, 480), (400, 700)):
        assert any(a <= x <= a + s and b <= y <= b + s for a, b, s in grid)
    assert all(a >= 0 and b >= 0 and a + s <= 540 and b + s <= 960 for a, b, s in grid)


def test_words_are_read_from_both_layouts(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    a.write_text(json.dumps([[0.1, 0.4, "hi"]]), encoding="utf-8")
    b.write_text(json.dumps({"segments": [{"words": [{"w": "hi", "start": 0.1, "end": 0.4}]}]}), encoding="utf-8")
    assert portrait.read_words(a) == portrait.read_words(b) == [(0.1, 0.4)]
    assert portrait.in_word(.2, [(0.1, 0.4)]) and not portrait.in_word(.9, [(0.1, 0.4)])


def test_setup_does_not_download_without_write(monkeypatch, tmp_path):
    monkeypatch.setattr(portrait, "CACHE", tmp_path)
    r = portrait.setup(False)
    assert r["status"] == "dry-run" and not list(tmp_path.iterdir()) and all(d["source"].startswith("https://") for d in r["setup_downloads"])


def test_reflection_becomes_neutral_and_a_coloured_wall_stays(tmp_path):
    np, Image = pytest.importorskip("numpy"), pytest.importorskip("PIL.Image")
    f = tmp_path / "a.png"
    im = np.zeros((400, 400, 3), np.uint8)
    im[:] = (90, 95, 180)                                    # blue wall
    im[80:340, 120:280] = (205, 160, 140)                    # face
    im[160:190, 150:180] = (60, 190, 120)                    # green reflection on a lens
    Image.fromarray(im).save(f)
    portrait.polish(f, 1.0, (110, 80, 290, 340))
    a = np.asarray(Image.open(f)).astype(int)
    lens, wall = a[175, 165], a[175, 112]
    assert lens.max() - lens.min() < 25 and wall[2] - wall[0] > 80 and (abs(wall - a[175, 40]) <= 3).all()


def test_light_treats_the_whole_picture_alike(tmp_path):
    np, Image = pytest.importorskip("numpy"), pytest.importorskip("PIL.Image")
    f = tmp_path / "a.png"
    dark, pale = (92, 62, 48), (214, 176, 158)
    im = np.zeros((200, 400, 3), np.uint8)
    im[:, :200], im[:, 200:] = dark, pale
    Image.fromarray(im).save(f)
    portrait.polish(f, .88, (120, 40, 280, 160))
    a = np.asarray(Image.open(f)).astype(int)
    assert 0 < a[100, 60].sum() - sum(dark) < 60 and 0 < a[100, 340].sum() - sum(pale) < 60      # a soft lift, no equalising of skin
    assert (abs(a[100, 60] - a[100, 150]) <= 1).all()                                             # the face box gets nothing extra on skin
