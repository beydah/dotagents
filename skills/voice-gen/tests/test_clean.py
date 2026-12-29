import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
np = pytest.importorskip("numpy"); pytest.importorskip("scipy"); pytest.importorskip("pedalboard")
import clean as C  # noqa: E402


@pytest.fixture(autouse=True)
def without_the_network(monkeypatch, tmp_path): monkeypatch.setattr(C, "DENOISER", tmp_path / "none.onnx")


def talk(noise=.004, seconds=6, second_half=1.0):
    t = np.arange(seconds * C.SR) / C.SR; rng = np.random.default_rng(2); v = sum(np.sin(2 * np.pi * 200 * k * t) / k for k in range(1, 12)) * (np.sin(2 * np.pi * .9 * t) > 0) * .08
    v = np.where(t < seconds / 2, v, v * second_half); return np.stack([v, v], 1) + rng.normal(0, noise, (len(t), 1))


def test_selftest():
    p = subprocess.run([sys.executable, str(SCRIPTS / "clean.py"), "--selftest"], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0 and json.loads(p.stdout)["status"] == "ok"


def test_background_falls_but_never_more_than_the_limit():
    x = talk(); y, r = C.clean(x); d = r["before"]["noise_db"] - r["after"]["noise_db"]
    assert 1.5 < d <= 4.3 and abs(r["before"]["speech_db"] - r["after"]["speech_db"]) < .6


def test_scene_levels_meet_in_the_middle():
    r = C.clean(talk(noise=1e-5, second_half=.63), cuts=[3.0])[1]; lv = [s["speech_db"] for s in r["after"]["scenes"]]; assert abs(lv[0] - lv[1]) < .6


def test_hum_is_found_and_removed():
    x = talk(noise=1e-5); t = np.arange(len(x)) / C.SR; h = x + sum(.012 / k * np.sin(2 * np.pi * 50 * k * t) for k in (1, 2, 3))[:, None]
    before = C.measure(h); y, r = C.clean(h); assert before["hum"]["tones"] == [50, 100, 150] and r["after"]["hum"]["db"] < C.HUM_DB
    assert abs(r["after"]["speech_db"] - C.measure(x)["speech_db"]) < .5         # 200 Hz is this speaker's own pitch and must stay


def test_hiss_sounds_survive():
    x = talk(); t = np.arange(len(x)) / C.SR; on = np.sin(2 * np.pi * .9 * t) > .97; s = np.diff(np.random.default_rng(4).normal(0, .05, len(t)), prepend=0) * on; r = C.clean(x + s[:, None])[1]
    assert r["steps"][0]["step"] == "background" and r["steps"][0]["consonants_db"] >= -C.CONSONANT_LOSS


def test_loudness_and_peak():
    y, i = C.loud(talk(), -14); assert abs(i["lufs"] + 14) < .3 and i["true_peak"] <= -1
