import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
np = pytest.importorskip("numpy"); pytest.importorskip("scipy")
import splice as S  # noqa: E402


def voice(seconds=2.0, hz=210):
    t = np.arange(int(seconds * S.SR)) / S.SR; v = sum(np.sin(2 * np.pi * hz * k * t + k) / k for k in range(1, 10)) * .08 * (1 + .3 * np.sin(2 * np.pi * 3 * t)); return np.stack([v, v * .9], 1)


def spec(**k): return {"edits": [{"id": "a", "start": 1.0, "end": 1.3, "room": "0.2-0.4"}], "pieces": [{"edit": "a", "from": .5, "to": .7, "free": "yes", **k}]}


def test_selftest():
    p = subprocess.run([sys.executable, str(SCRIPTS / "splice.py"), "--selftest"], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0 and json.loads(p.stdout)["status"] == "ok"


def test_length_and_everything_outside_stay():
    x = voice(); y, r = S.repair(x, S.edits(spec()), "own")
    assert y.shape == x.shape and (y[:int(.99 * S.SR)] == x[:int(.99 * S.SR)]).all() and (y[int(1.31 * S.SR):] == x[int(1.31 * S.SR):]).all()
    assert r["edits"][0]["joins"][-1]["at"] == 1.3


def test_same_input_same_result():
    x = voice(); a = S.repair(x, S.edits(spec(hz="230-200")), "own")[0]; S._memo.clear(); assert (a == S.repair(x, S.edits(spec(hz="230-200")), "own")[0]).all()


def test_pitch_target_is_reached():
    y = S.repair(voice(), S.edits(spec(hz="250-250")), "own")[0]; f, _ = S.pitch(y[int(1.05 * S.SR):int(1.25 * S.SR), 0], S.SR); assert abs(np.median(f[f > 0]) - 250) < 6


def test_problems_are_named():
    for bad, word in (({"edits": [{"id": "a", "start": 1, "end": 1.3}], "pieces": [{"edit": "a", "from": "gap", "length": .1}]}, "room"), ({"edits": [], "pieces": []}, "no edits")):
        with pytest.raises(ValueError, match=word): S.edits(bad)


def test_patch_touches_only_the_span():
    a, b = voice(), voice(hz=300); y, r = S.patch(a, b, [(1.0, 1.2)]); assert r["outside_same"] and (y[int(1.1 * S.SR)] == b[int(1.1 * S.SR)]).all() and (y[int(.98 * S.SR)] == a[int(.98 * S.SR)]).all()
