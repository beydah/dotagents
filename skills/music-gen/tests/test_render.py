import importlib.util
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
np = pytest.importorskip("numpy"); pytest.importorskip("scipy"); pytest.importorskip("pedalboard")
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(f"mg_{name}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


R, C = load("render"), load("compose")


def synth_only(score):
    """Keep the synthesised parts, so the test needs no instrument pack."""
    score["parts"] = {k: p for k, p in score["parts"].items() if p["inst"].startswith("synth-")}
    return score


class NoBank:
    used = set()


def test_loudness_and_peak_meters():
    t = np.arange(3 * R.SR) / R.SR; x = np.vstack([np.sin(2 * np.pi * 997 * t)] * 2) * 10 ** (-23 / 20)
    assert abs(R.lufs(x) + 23) < .15 and abs(R.true_peak(x) + 23) < .1


def test_timing_is_human_but_the_hit_is_exact():
    s = C.make({"style": "electronic", "seconds": 8, "tries": 6}); ev = R.perform(s)
    kicks = [e for e in ev if e["part"] == "dr-kick"]
    assert abs(kicks[-1]["t"] - s["hit"]) < 1e-3
    off = [e["t"] - e["at"] for e in ev if e["role"] == "lead" and e["at"] < s["hit"] - .1]
    assert np.std(off) > .0005 and max(map(abs, off)) < .05


def test_master_hits_the_target_and_repeats():
    s = synth_only(C.make({"style": "electronic", "seconds": 6, "tries": 6}))
    (a, stems, info), (b, _, _) = R.render(s, bank=NoBank()), R.render(s, bank=NoBank())
    assert np.array_equal(a, b) and a.shape == (2, 6 * R.SR)
    assert abs(info["lufs"] + 16) < .6 and info["true_peak"] <= -1.4 and set(stems) == set(s["parts"])
    assert np.abs(a[:, -1000:]).max() < .01


def test_missing_pack_stops_with_a_clear_message(tmp_path, monkeypatch):
    monkeypatch.setenv("MUSIC_GEN_HOME", str(tmp_path))
    with pytest.raises(FileNotFoundError, match="samples.py build"):
        R.Bank()
