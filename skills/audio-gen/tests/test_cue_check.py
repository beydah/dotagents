import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "cue_check.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout.strip().splitlines()[-1])


def load():
    spec = importlib.util.spec_from_file_location("cue_check", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_selftest():
    code, out = run("--selftest", "--json")
    assert code == 0 and out["status"] == "ok"



def test_template_example_cues_fit():
    mod = load()
    spec = mod.read_data(SKILL / "templates" / "spec-example-promo-50s.toon")
    assert mod.calculate(spec) == []


def test_missing_key_fails(tmp_path):
    f = tmp_path / "c.toon"
    f.write_text("duration: 5\n", encoding="utf-8")
    code, out = run("--input", f, "--json")
    assert code == 1 and out["status"] == "fail"


def test_taste_limits():
    mod = load()
    busy = {"duration": 5, "cuts": [1.0], "sfx": [{"t": .2 * i, "kind": "swipe"} for i in range(10)] + [{"t": 2.5, "kind": "impact"}, {"t": 3.0, "kind": "impact"}]}
    notes = " ".join(mod.lint(busy))
    assert all(w in notes for w in ("per 10 s", "bright", "three times", "big hits", "not on a cut"))
    assert mod.lint({"duration": 20, "cuts": [4], "sfx": [{"t": 4, "kind": "whoosh"}, {"t": 9, "kind": "bell"}]}) == []
