"""Rules of speaker_check.py: captions, texts, colour jump, series."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import speaker_check as sc  # noqa: E402

pytestmark = pytest.mark.static


def cap(line1, line2="", start=0.0, spoken=3.0, end=3.2):
    return dict(start=start, spoken=spoken, end=end, line1=line1, line2=line2)


def run(cards, end=60, px=25):
    return sc.caption_problems(cards, lambda s: px * len(s), end)


def test_selftest():
    assert sc.selftest()["status"] == "ok"


def test_good_caption_passes():
    assert run([cap("Merhaba, ben Ada.", "Sizi bekliyorum.")]) == ([], [])


def test_speed_width_and_length_are_errors():
    err, _ = run([cap("Bu cümle iki saniyede okunamayacak", "kadar uzun yazılmış bir cümledir", spoken=1.9, end=2)])
    assert any("characters per second" in e for e in err)
    assert any("px wide" in e for e in run([cap("x" * 40)])[0])
    assert any("on screen" in e for e in run([cap("Evet", spoken=.4, end=.5)])[0])


def test_overlap_and_late_end_are_errors():
    err, _ = run([cap("Bir cümle"), cap("Başka cümle", start=3.0, spoken=5, end=5.5)], end=5)
    assert any("previous" in e for e in err) and any("after speech_end" in e for e in err)


@pytest.mark.parametrize("text,warned", [("Bizde 3 okul bulunuyor", True), ("10 Ocak'ta görüşelim", False), ("Saat 13:00 gibi", False), ("Yüzde %5 daha", False), ("14 yaş üstü", False)])
def test_small_numbers_are_words(text, warned):
    assert any("as a word" in w for w in run([cap(text)])[1]) == warned


def test_event_name_must_be_complete():
    d = dict(name="Ada", org="North School", role="Head", video="v", colors=dict(main="#111111", accent="#222222"), speech_end=1, captions=dict(cards=[1]))
    ev = dict(full_name="City Schools Open Day", heading=["Open", "Day"], city="x", day=1, date=["a"], time="1", venue="v", address=["a"], footer="f")
    assert any("full_name" in e for e in sc.text_problems(d, ev)[0])
    assert sc.text_problems(d, dict(ev, heading=["City Schools", "Open Day"]))[0] == []


def test_placeholder_and_missing_role():
    d = dict(name="<name>", org="North School", role="", video="v", colors=dict(main="navy", accent="#222222"), speech_end=1, captions=dict(cards=[1]))
    err, warn = sc.text_problems(d, {})
    assert any("placeholder" in e for e in err) and any("colors.main" in e for e in err) and any("never invent" in w for w in warn)


def test_colour_jump_is_not_movement():
    np = pytest.importorskip("numpy")
    a = np.zeros((40, 40, 3)) + 100
    a[:, :10] = 200
    moved = np.roll(a, 7, axis=1)
    assert sc.shift(a, moved) == 0 and sc.shift(a, a + [3, 0, 0]) == pytest.approx(3)


def test_series_finds_other_event_and_same_neighbour():
    rows = [dict(slug=s, event=e, org=s, cover=c, endcard=x, music="") for s, e, c, x in (("a", "1", "poster", "ticket"), ("b", "1", "poster", "bands"), ("c", "2", "split", "canopy"))]
    err, warn = sc.series_problems(rows)
    assert len(err) == 1 and "event" in err[0] and len(warn) == 1 and "poster" in warn[0]
