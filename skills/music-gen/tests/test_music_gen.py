import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "music_gen.py"
spec = importlib.util.spec_from_file_location("mg_main", SCRIPT)
G = importlib.util.module_from_spec(spec); spec.loader.exec_module(G)


def run(*args, env=None):
    p = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8", env=env)
    return p.returncode, json.loads(p.stdout.strip().splitlines()[-1])


def test_selftest():
    code, out = run("--selftest", "--json")
    assert code == 0 and out["status"] == "ok"


def test_styles_and_templates_agree():
    code, out = run("styles", "--json")
    toon = G.sibling("samples")._toon()
    for name in ("brief", "brief-endcard"):
        b = toon.load(SKILL / "templates" / f"{name}.toon")
        assert b["style"] in out["styles"] and b["hit"] < b["seconds"]
        s = G.sibling("compose").make({k: v for k, v in b.items() if v not in ("", None)} | {"tries": 4})
        assert abs(s["hit"] - b["hit"]) < 1e-6


def test_missing_pack_stops_before_any_work(tmp_path):
    import os
    code, out = run("make", "--style", "warm", "--seconds", 8, "--out", tmp_path / "o", "--json", env=os.environ | {"MUSIC_GEN_HOME": str(tmp_path / "none")})
    assert code == 1 and "pack" in out["errors"][0] and not (tmp_path / "o").exists()


def test_loop_joins_without_a_step():
    np = pytest.importorskip("numpy")
    x = np.cumsum(np.random.default_rng(1).normal(0, 1, (2, 48000 * 5)), axis=1); x /= np.abs(x).max()
    y = G.cut_loop(x, .5, 3.0)
    assert y.shape == (2, 144000) and np.abs(y[:, 0] - y[:, -1]).max() < 5 * np.abs(np.diff(y)).max()
    with pytest.raises(ValueError):
        G.cut_loop(x, 3.0, 3.0)


def test_mux_keeps_the_picture_and_the_source(tmp_path):
    pytest.importorskip("imageio_ffmpeg"); v, m, o = (tmp_path / n for n in ("v.mp4", "m.wav", "o.mp4"))
    G.run(["-f", "lavfi", "-i", "testsrc=s=320x240:r=25:d=3", "-f", "lavfi", "-i", "sine=f=300:d=3", "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac", v])
    G.run(["-f", "lavfi", "-i", "sine=f=600:d=1.5", m]); before = v.read_bytes()
    code, out = run("mux", "--video", v, "--music", m, "--at", 1, "--out", o, "--json")
    assert code == 0 and out["true_peak"] <= -1 and v.read_bytes() == before
    assert run("mux", "--video", v, "--music", m, "--out", v, "--json")[0] == 1
