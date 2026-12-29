import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import check as K  # noqa: E402


def words(*w): return [[i * .5, i * .5 + .4, t, .95] for i, t in enumerate(w)]


def test_selftest():
    p = subprocess.run([sys.executable, str(SCRIPTS / "check.py"), "--selftest"], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0 and json.loads(p.stdout)["status"] == "ok"


def test_doubled_missing_and_wrong_words():
    assert K.compare("çok keyifli", words("Çok", "keyifli."))["pass"]
    assert K.compare("istediğinizde ise", words("istediğinizde", "izde", "ise"))["extra"][0]["word"] == "izde"
    assert K.compare("hep canlı burada", words("hep", "burada"))["missing"] == ["canlı"]


def test_apostrophe_parts_are_one_word():
    assert K.together([[0, 1, "Park", .9], [1, 1.2, "'ın", .8]]) == [[0, 1.2, "Park'ın", .8]]


def test_dragged_word_is_doubtful():
    w = [[i, i + .4, "kelime", .95] for i in range(6)]; w[3][1] = 4.4; assert [d["at"] for d in K.doubtful(w)] == [3]


def test_numbers_from_the_speech_model_are_accepted():
    np = pytest.importorskip("numpy"); w = [[np.float64(i), np.float64(i + .4), "kelime", np.float32(.4)] for i in range(4)]; d = K.doubtful(w); assert len(d) == 4 and json.dumps(d)


def test_lips_against_letters():
    q = lambda p, s: {"p": p, "s": s, "e": s + .06}; r = K.match([(1.0, 1.08), (2.0, 2.04), (3.0, 3.04)], [q("m", 1.09), q("b", 2.07), q("p", 2.87)], (.5, 3.5))
    assert r["scene_delay_ms"] in range(60, 90) and [s["ok"] for s in r["sounds"]] == [True, True, False] and r["lips_without_sound"] == [(3.0, 3.04)]


def test_two_lip_sounds_share_one_closing():
    r = K.match([(1.0, 1.1)], [{"p": "p", "s": 1.05, "e": 1.12}, {"p": "m", "s": 1.12, "e": 1.18}], (.5, 1.5), .07); assert [s["letter"] for s in r["sounds"]] == ["pm"] and r["pass"]


def test_mouth_on_a_drawn_face(tmp_path):
    np = pytest.importorskip("numpy"); pytest.importorskip("scipy"); imageio_ffmpeg = pytest.importorskip("imageio_ffmpeg")
    W, H, n = 320, 400, 24; yy, xx = np.mgrid[:H, :W]; raw = b""; rng = np.random.default_rng(1); back = rng.integers(60, 120, (H, W, 1)).repeat(3, 2)
    for i in range(n):
        f = back.copy(); dx = int(6 * np.sin(i / 5)); cx = 160 + dx; f[((xx - cx) / 84) ** 2 + ((yy - 200) / 115) ** 2 < 1] = (215, 165, 140)
        for e in (-34, 34): f[((xx - cx - e) / 13) ** 2 + ((yy - 165) / 6) ** 2 < 1] = (30, 25, 25)
        f[(abs(xx - cx) < 5 + (yy - 170) / 6) & (yy > 170) & (yy < 215)] = (190, 135, 115); o = 0 if 8 <= i < 13 else 11
        f[((xx - cx) / 30) ** 2 + ((yy - 250) / (8 + o)) ** 2 < 1] = (190, 80, 85)
        if o: f[((xx - cx) / 22) ** 2 + ((yy - 250) / o) ** 2 < 1] = (35, 12, 12)
        raw += f.astype("uint8").tobytes()
    v = tmp_path / "f.mp4"; subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "24", "-i", "-", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(v)], input=raw, check=True)
    t, a, wide, q, _ = K.mouth(v, (160, 250), 168, (0, 1)); shut = K.closed(t, a); assert len(t) == n and min(q) > .8 and len(shut) == 1 and abs(shut[0][0] - 8 / 24) < .05 and abs(shut[0][1] - 12 / 24) < .05
