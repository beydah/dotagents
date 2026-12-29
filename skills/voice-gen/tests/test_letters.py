import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import letters as L  # noqa: E402


def rows(text, bad=()):
    return [{"p": c, "s": round(i * .08, 3), "e": round(i * .08 + .08, 3), "w": "w", "hz": 200 if L.CLASS[c] in "VNLB" else 0, "db": -20, "bad": i in bad} for i, c in enumerate(text)]


def test_selftest():
    p = subprocess.run([sys.executable, str(SCRIPTS / "letters.py"), "--selftest"], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0 and json.loads(p.stdout)["status"] == "ok"


def test_turkish_spelling():
    assert L.spell("İSTEDİĞİNİZDE") == list("istediinizde") and L.spell("ILIK") == list("ılık")
    assert L.spell("Emirates", {"emirates": "emıreyts"}) == list("emıreyts")


def test_wrong_sound_is_not_borrowed_and_right_ones_stay():
    r = rows("ünlübugünlon", bad=(1,)); best = L.find(r, "ünlü")["options"][0]["pieces"]
    assert all(not (p["a"] < .16 and p["b"] > .08) for p in best)          # the marked n is left alone
    assert "".join(p["letters"] for p in best) == "ünlü"


def test_neighbours_become_one_piece():
    assert [p["letters"] for p in L.find(rows("makanlar"), "kanla")["options"][0]["pieces"]] == ["kanla"]


def test_missing_sound_is_named():
    r = L.find(rows("makan"), "çak"); assert r["missing"] == ["ç"] and not r["options"]


def test_d_after_n_is_not_put_between_vowels():
    r = rows("kendiradi"); r[3]["e"] = r[3]["s"] + .025; best = L.find(r, "adi", near=0)["options"][0]["pieces"]; assert [p["letters"] for p in best] == ["adi"]
    r = rows("sendimakadanis"); r[3]["e"] = r[3]["s"] + .025; best = L.find(r, "edi")["options"][0]["pieces"]; assert best[1]["a"] == round(9 * .08, 3)


def test_same_source_is_not_used_twice_in_a_row():
    r = L.find(rows("kanilanil"), "nii")["options"][0]["pieces"]; assert all(p["b"] <= q["a"] or q["b"] <= p["a"] for p, q in zip(r, r[1:]))


def test_dragged_letter_is_listed():
    r = rows("kanlarsokakta"); r[5]["e"] += .3; assert [q["letter"] for q in L.odd(r)] == ["r"]


def test_align_finds_a_hiss_between_two_tones():
    np = pytest.importorskip("numpy"); pytest.importorskip("librosa"); sr = L.SR; t = np.arange(int(.2 * sr)) / sr; rng = np.random.default_rng(1)
    tone = sum(np.sin(2 * np.pi * 180 * k * t) / k for k in range(1, 8)) * .1; hiss = rng.normal(0, .05, int(.12 * sr)); hiss = np.diff(hiss, prepend=0); quiet = rng.normal(0, 1e-4, int(.4 * sr))
    x = np.concatenate([quiet, tone, hiss, tone, quiet, tone, hiss, tone, quiet]).astype("float32"); seg = L.align(x, [[.4, .92, "asa", .9], [1.32, 1.84, "asa", .9]])
    s = [q for q in seg if q[0] == "s"]; assert len(s) == 2 and abs(s[0][2] - .6) < .03 and abs(s[0][3] - .72) < .03
