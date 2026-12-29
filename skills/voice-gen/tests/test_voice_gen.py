import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
np = pytest.importorskip("numpy"); pytest.importorskip("scipy")
import voice_gen as V  # noqa: E402
from splice import SR, fit, edits  # noqa: E402

TEXT = "bugünlerdekanlıalanlarmeyveçokgüzel"


def recording(bad=()):
    r, t = [], .5
    for i, c in enumerate(TEXT): d = V.TYPICAL_MS[V.CLASS[c]] / 1000; r.append({"p": c, "s": round(t, 3), "e": round(t + d, 3), "w": "w", "hz": 210 if V.CLASS[c] in "VNLB" else 0, "db": -18, "bad": i in bad}); t += d
    n = np.arange(int((t + 1) * SR)) / SR; return r, sum(np.sin(2 * np.pi * 210 * k * n) / k for k in range(1, 8)) * .06


def test_selftest():
    p = subprocess.run([sys.executable, str(SCRIPTS / "voice_gen.py"), "--selftest"], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0 and json.loads(p.stdout)["status"] == "ok"


def test_options_differ_and_end_on_time():
    r, x = recording(); i = TEXT.index("çok"); a, b = r[i]["s"], r[i + 4]["e"]; o = V.plan(r, x, {"id": "k", "start": a, "end": b, "say": "kanlı"}, 3)
    assert len(o) >= 2 and len({str(e["pieces"]) for e in o}) == len(o)
    for e in o: s, _, used, over = fit(x, e, "own"); assert abs(len(s) - over - (b - a) * SR) < 3 and all(p["from"] == "gap" or .5 < p["length"] / (p["to"] - p["from"]) < 1.9 for p in used)


def test_right_sounds_stay_in_place():
    i = TEXT.index("kanlı"); r, x = recording(bad=(i + 1,)); o = V.plan(r, x, {"id": "k", "start": r[i]["s"], "end": r[i + 4]["e"], "say": "kanlı"}, 1)[0]
    assert (o["start"], o["end"]) == (r[i + 1]["s"], r[i + 1]["e"]) and all(p["from"] != r[i + 1]["s"] for p in o["pieces"])


def test_no_silence_inside_a_word():
    i = TEXT.index("kanlı"); r, x = recording(bad=(i + 1,))
    for q in r[i + 1:]: q["s"] += .06; q["e"] += .06                       # the wrong a lasted 60 ms longer
    r[i + 1]["s"] -= .06; o = V.plan(r, x, {"id": "k", "start": r[i]["s"], "end": r[i + 4]["e"], "say": "kanlı"}, 3)
    assert o and all(p["from"] != "gap" for e in o for p in e["pieces"])


def test_dragged_word_ends_early_and_the_room_follows():
    r, x = recording(); i = TEXT.index("çok"); o = V.plan(r, x, {"id": "k", "start": r[i]["s"], "end": r[i]["s"] + .9, "say": "kan"}, 1)[0]; assert o["pieces"][-1]["from"] == "gap" and o["pieces"][-1]["length"] > .3


def test_spec_goes_through_toon():
    r, x = recording(); e = V.plan(r, x, {"id": "k", "start": 1.0, "end": 1.3, "say": "bugün"}, 1); q = edits(V.toon().loads(V.toon().dumps(V.as_spec("a.wav", e))))[0]; assert q["say"] == "bugün" and [p["from"] for p in q["pieces"]] == [p["from"] for p in e[0]["pieces"]]


def test_reference_skips_repairs_and_cuts(tmp_path):
    sf = pytest.importorskip("soundfile"); t = np.arange(24 * SR) / SR; v = np.sin(2 * np.pi * 200 * t) * .1 * (np.sin(2 * np.pi * 2 * t) > -.8); sf.write(str(tmp_path / "a.wav"), np.stack([v, v], 1), SR)
    w = [[i * .5 + .02, i * .5 + .48, f"w{i}" + ("." if i % 16 == 15 else ""), .95] for i in range(48)]; r = V.reference(tmp_path / "a.wav", w, tmp_path / "ref.wav", skip=[(1, 2)], cuts=[17.0])
    assert r["from"] >= 7.9 and r["to"] <= 16.2 and r["text"].endswith("w31.") and (tmp_path / "ref.txt").is_file()


def test_setup_without_write_downloads_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(V, "KIT", tmp_path / "kit"); r = V.setup(); assert not r["ready"] and len(r["missing"]) == 3 and not (tmp_path / "kit").exists()
