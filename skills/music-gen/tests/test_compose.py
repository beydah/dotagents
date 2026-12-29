import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "compose.py"
spec = importlib.util.spec_from_file_location("mg_compose", SCRIPT)
C = importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
STYLES = list(C.library()["styles"])


def test_selftest():
    p = subprocess.run([sys.executable, str(SCRIPT), "--selftest", "--json"], capture_output=True, text=True)
    assert p.returncode == 0 and json.loads(p.stdout.strip().splitlines()[-1])["status"] == "ok"


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("seconds", [4, 9, 31])
def test_every_style_and_length_ends_on_the_hit(style, seconds):
    s = C.make({"style": style, "seconds": seconds, "tries": 6})
    assert C.check(s)["errors"] == []
    assert abs(s["start"] + s["beats"] * 60 / s["bpm"] - s["hit"]) < .002
    assert s["melody"][-1][0] == s["beats"] and s["seconds"] - s["hit"] >= .5


def test_tempo_moves_toward_the_cuts():
    cuts = [2.13, 4.26, 6.39]
    free, fitted = (C.fit_grid(12.8, 10.65, (100, 125), c) for c in ((), cuts))
    err = lambda g: max(abs((c - g["start"]) * g["bpm"] / 30 - round((c - g["start"]) * g["bpm"] / 30)) * 30 / g["bpm"] for c in cuts)
    assert err(fitted) <= err(free) + 1e-9 and err(fitted) < .034


def test_options_differ_and_seed_repeats():
    a = [C.make({"style": "advert", "seconds": 12, "option": i, "tries": 6}) for i in range(3)]
    assert len({s["lead"] for s in a}) == 3 and len({s["figure"] for s in a}) == 3
    assert a[1] == C.make({"style": "advert", "seconds": 12, "option": 1, "tries": 6})


def test_bad_brief_is_refused():
    p = subprocess.run([sys.executable, str(SCRIPT), "--style", "polka", "--seconds", "8", "--json"], capture_output=True, text=True)
    assert p.returncode == 1 and "polka" in p.stdout
    with pytest.raises(ValueError):
        C.make({"style": "warm", "seconds": 8, "hit": 7.9})
