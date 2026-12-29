import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sfx.py"
spec = importlib.util.spec_from_file_location("ag_sfx", SCRIPT)
F = importlib.util.module_from_spec(spec); spec.loader.exec_module(F)


def test_selftest():
    p = subprocess.run([sys.executable, str(SCRIPT), "--selftest", "--json"], capture_output=True, text=True)
    assert p.returncode == 0 and json.loads(p.stdout.strip().splitlines()[-1])["status"] == "ok"


def test_unknown_effect_is_refused():
    with pytest.raises(ValueError, match="quack"):
        F.make("quack")


def test_takes_differ_and_seed_repeats():
    np = pytest.importorskip("numpy"); pytest.importorskip("scipy")
    a, b, c = F.make("tock", 1)[0], F.make("tock", 2)[0], F.make("tock", 1)[0]
    assert np.array_equal(a, c) and not (a.shape == b.shape and np.allclose(a, b))


def test_tonal_effect_follows_the_key():
    np = pytest.importorskip("numpy"); pytest.importorskip("scipy")
    for root in (60, 65):
        x = F.make("bell", 1, key_root=root)[0].mean(0); f = np.fft.rfftfreq(len(x), 1 / F.SR); peak = f[np.abs(np.fft.rfft(x)).argmax()]
        assert abs(12 * np.log2(peak / F.hz(root))) < .6
