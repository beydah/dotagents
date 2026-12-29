import json, subprocess, sys
from pathlib import Path
import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "motion_audio.py"


def run(*args):
    r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, json.loads(r.stdout.strip().splitlines()[-1])


def test_selftest():
    code, out = run("--selftest", "--json")
    assert code == 0 and out["status"] == "ok"


def test_catalog_contract():
    code, out = run("--json")
    assert out["status"] == "ok" and len(out["sfx"]) == 16


def test_render_template_cues(tmp_path):
    pytest.importorskip("numpy", reason="audio synthesis needs numpy")
    cues = tmp_path / "cues.toon"
    text = (SKILL / "templates" / "cues.toon").read_text(encoding="utf-8")
    head = text.split("sfx[")[0].replace("duration: 15", "duration: 2")
    cues.write_text(head + "sfx[1]{t,type}:\n  0.2,pop\n", encoding="utf-8")
    code, out = run(cues, "--out", "a.wav", "--json")
    assert code == 0 and out["status"] == "ok" and (tmp_path / "a.wav").stat().st_size > 1000


def test_invalid_cues(tmp_path):
    bad = tmp_path / "cues.toon"
    bad.write_text("duration: -1\nmood: nope\n", encoding="utf-8")
    code, out = run(bad, "--out", "a.wav", "--json")
    assert code != 0 and out["status"] == "error"


REEL = ('<div data-duration="6"></div><script type="application/json" id="cues">'
        '{"bpm":120,"style":"STYLE","key":KEY,"cuts":[1,2],"cues":[[0.5,"EFFECT"]]}</script>')


def _reel(tmp_path, style="funk", key="0", effect="pop", engine="builtin"):
    f = tmp_path / f"{style}{key}{effect}.html"
    f.write_text(REEL.replace("STYLE", style).replace("KEY", key).replace("EFFECT", effect), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), "reel", str(f), "--engine", engine, "--json"], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, json.loads(r.stdout), f.with_suffix(".wav")


def test_reel_scores_every_style_repeatably_and_transposes(tmp_path):
    pytest.importorskip("numpy")
    seen = set()
    for style, key in (("funk", "0"), ("funk", "3"), ("jazz", "0"), ("house", "0"), ("lofi", "0"), ("trap", "0")):
        code, out, wav = _reel(tmp_path, style, key)
        assert code == 0 and out["tracks"][0]["seconds"] == 6.0
        seen.add(wav.read_bytes())
    first = _reel(tmp_path)[2].read_bytes()
    assert len(seen) == 6 and first in seen


@pytest.mark.parametrize("kw", [{"style": "polka"}, {"effect": "boom"}])
def test_reel_rejects_unknown_style_or_effect(tmp_path, kw):
    pytest.importorskip("numpy")
    code, out, wav = _reel(tmp_path, **kw)
    assert code == 1 and out["status"] == "error" and not wav.exists()


def test_repeated_reel_effects_vary_but_the_first_is_untouched():
    pytest.importorskip("numpy")
    import importlib.util
    spec = importlib.util.spec_from_file_location("ma_vary", SCRIPT)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    assert m.reel_vary("tick", 0) == (0, 0)
    takes = [m.reel_vary("tick", i) for i in range(12)]
    assert all(a != b for a, b in zip(takes, takes[1:]))  # never the same take twice in a row
    assert all(abs(p) <= 1 and -2 <= g <= 0 for p, g in takes)
    assert all(m.reel_vary("chime", i)[0] == 0 for i in range(6))  # tonal effects stay in key


def test_reel_uses_real_instruments_when_the_pack_is_ready(tmp_path):
    np = pytest.importorskip("numpy")
    import importlib.util
    spec = importlib.util.spec_from_file_location("ma", SCRIPT); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    G = m.music_gen()
    if G is None:
        code, out, _ = _reel(tmp_path, engine="music-gen")
        assert code == 1 and "music-gen" in out["error"]
        pytest.skip("instrument pack not installed")
    x, s, info, key = m.reel_score(G, {"style": "lofi", "bpm": 88, "cuts": [2.7273, 5.4545]}, 9.0, 5)
    assert s["start"] == 0 and abs(s["bpm"] - 88) < 1e-6 and -6 <= key <= 6 and x.shape == (2, 9 * 48000)
    assert [round(k["from"] * 60 / 88, 2) for k in s["sections"]] == [0, 2.73, 5.45]


def test_engine_falls_back_when_music_gen_is_missing(tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    import importlib.util
    spec = importlib.util.spec_from_file_location("mb", SCRIPT); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    monkeypatch.setattr(m, "music_gen", lambda: None)
    f = tmp_path / "r.html"; f.write_text(REEL.replace("STYLE", "trap").replace("KEY", "0").replace("EFFECT", "pop"), encoding="utf-8")
    assert m.reel_build(f, tmp_path / "r.wav")["engine"] == "builtin"
