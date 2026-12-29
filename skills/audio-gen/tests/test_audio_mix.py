import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "audio_mix.py"
spec = importlib.util.spec_from_file_location("ag_mix", SCRIPT)
M = importlib.util.module_from_spec(spec); spec.loader.exec_module(M)
np = pytest.importorskip("numpy"); pytest.importorskip("scipy"); pytest.importorskip("pedalboard"); pytest.importorskip("imageio_ffmpeg")


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout.strip().splitlines()[-1])


def noise_burst(path, spans, seconds=6, level=.1):
    x = np.zeros((2, seconds * M.SR)); rng = np.random.default_rng(1)
    for a, b in spans:
        n = int((b - a) * M.SR); x[:, int(a * M.SR):int(a * M.SR) + n] = M.meters().bp(rng.normal(0, level, n), 300, 3000, 1)
    M.meters().write(path, x); return path


def test_selftest():
    code, out = run("--selftest", "--json")
    assert code == 0 and out["status"] == "ok"


def test_music_goes_down_under_the_voice(tmp_path):
    noise_burst(tmp_path / "music.wav", [(0, 9)], 9); noise_burst(tmp_path / "voice.wav", [(2, 4)])
    _, stems, info = M.mix({"duration": 9, "music": "music.wav", "voice": "voice.wav"}, tmp_path)
    level = lambda a, b: 20 * np.log10(np.sqrt((stems["music"][:, int(a * M.SR):int(b * M.SR)] ** 2).mean()))
    assert 7 < level(.5, 1.7) - level(2.6, 3.8) < 14 and abs(level(.5, 1.7) - level(5.8, 7.2)) < 1.5
    assert abs(info["lufs"] + 14) < .7 and info["true_peak"] <= -1.3


def test_buried_effect_is_reported(tmp_path):
    noise_burst(tmp_path / "music.wav", [(0, 6)])
    _, _, info = M.mix({"duration": 6, "music": "music.wav", "sfx": [{"t": 2, "kind": "thud"}, {"t": 4, "kind": "whoosh", "db": -30}]}, tmp_path)
    assert "buried" in info["cues"][1]["note"] and "buried" not in info["cues"][0]["note"]


def test_mux_copies_the_picture_and_never_overwrites(tmp_path):
    v = tmp_path / "in.mp4"
    subprocess.run([M.ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:r=25:d=3", "-f", "lavfi", "-i", "sine=f=300:d=3", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", str(v)], check=True)
    before = v.read_bytes(); s = tmp_path / "spec.json"
    s.write_text(json.dumps({"duration": 3, "video": "in.mp4", "voice": "video", "sfx": [{"t": 1, "kind": "whoosh"}]}), encoding="utf-8")
    code, out = run(s, "--out", tmp_path / "mix.wav", "--mux", tmp_path / "out.mp4", "--json")
    assert code == 0 and abs(out["mp4_lufs"] + 14) < 1 and v.read_bytes() == before
    assert run(s, "--out", tmp_path / "mix.wav", "--mux", v, "--json")[0] == 1 and v.read_bytes() == before


def test_bad_spec_is_refused(tmp_path):
    s = tmp_path / "spec.json"; s.write_text('{"duration": 3, "sfx": [{"t": 9, "kind": "quack"}]}', encoding="utf-8")
    code, out = run(s, "--json")
    assert code == 1 and len(out["errors"]) == 2
