import importlib.util
import json
import subprocess
import sys
import wave
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "listen.py"
spec = importlib.util.spec_from_file_location("mg_listen", SCRIPT)
L = importlib.util.module_from_spec(spec); spec.loader.exec_module(L)


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout.strip().splitlines()[-1])


def save(path, x, sr=22050):
    np = pytest.importorskip("numpy")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    return path


def _clicks(path, bpm, first, seconds=16, sr=22050):
    np = pytest.importorskip("numpy")
    x = np.random.default_rng(1).normal(0, .004, int(seconds * sr)); t = np.arange(int(.05 * sr)) / sr
    hit = np.sin(2 * np.pi * 180 * t) * np.exp(-t / .012); k = first
    while k < seconds - .1:
        i = int(k * sr); x[i:i + len(hit)] += .8 * hit; k += 60 / bpm
    return save(path, x)


def test_selftest():
    code, out = run("--selftest", "--json")
    assert code == 0 and out["status"] == "ok"


def test_grid():
    assert run("--grid", "--bpm", 60, "--seconds", 3, "--json")[1]["beats"] == [0.0, 1.0, 2.0]
    assert run("--grid", "--bpm", 0, "--seconds", 3, "--json")[0] == 1


@pytest.mark.parametrize("bpm,first", [(123.0, .37), (92.5, .1)])
def test_detects_tempo_and_first_beat_from_audio(tmp_path, bpm, first):
    code, out = run("--beats", _clicks(tmp_path / "a.wav", bpm, first), "--json")
    assert code == 0 and abs(out["bpm"] - bpm) < .3
    assert abs(out["first_beat"] - first) < .03 and abs(out["bar_s"] - 240 / out["bpm"]) < .01


def test_silent_audio_is_refused(tmp_path):
    np = pytest.importorskip("numpy")
    code, out = run("--beats", save(tmp_path / "s.wav", np.zeros(22050 * 5)), "--json")
    assert code == 1 and out["status"] == "fail"


def test_late_or_clipped_music_fails():
    np = pytest.importorskip("numpy"); pytest.importorskip("scipy"); pytest.importorskip("pedalboard")
    s = L.sibling("compose").make({"style": "warm", "seconds": 8, "tries": 8}); t = np.arange(8 * 48000) / 48000
    def tone(at):
        env = np.exp(-np.maximum(0, t - at) / .8) * (t >= at) + .08 * np.exp(-t / 3)
        return np.vstack([sum(np.sin(2 * np.pi * f * t) for f in (180, 240, 300))] * 2) * env * .2
    assert abs(L.measure(tone(s["hit"]), s)["hit_offset_ms"]) < 12
    late = L.measure(tone(s["hit"] + .09), s)
    assert L.judge(s, late, L.paper(s))["detail"]["hit"] == 0
    assert L.judge(s, late | {"hit_offset_ms": 0, "true_peak": .5}, L.paper(s))["verdict"] == "FAIL"
