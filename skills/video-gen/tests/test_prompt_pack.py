import json, subprocess, sys
from pathlib import Path
import pytest

pytestmark = pytest.mark.static
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "prompt_pack.py"


def run(*args):
    r = subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, json.loads(r.stdout.strip().splitlines()[-1])


def test_selftest():
    code, out = run("--selftest", "--json")
    assert code == 0 and out["status"] == "ok"


def test_limits_reference_is_toon():
    code, out = run("--selftest", "--json")
    assert out["cases"] >= 10 and not out["fails"]


def test_valid_package(tmp_path):
    (tmp_path / "prompts.json").write_text(json.dumps({"scenes": [{"scene": "s01", "model": "veo-3.1", "duration": 8,
                                                        "aspect": "9:16", "prompt": "A student walks across a schoolyard at dawn."}]}))
    code, out = run(tmp_path, "--json")
    assert code == 0 and out["status"] in ("ok", "warn")


def test_missing_package(tmp_path):
    code, out = run(tmp_path, "--json")
    assert code != 0 and out["status"] == "error"


def test_craft_accepts_a_well_written_turkish_scene():
    import importlib.util
    spec = importlib.util.spec_from_file_location("pp_craft", SCRIPT); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    who = "Elif: 17-year-old girl, short dark hair, green school jumper, small silver earring"
    p = ("Medium shot, eye level, 50 mm, camera locked. " + who.split(": ")[1] + ", three-quarter to the camera, sits at a wooden library table and closes a book. "
         "Soft window light from the left, late morning, dust in the beam. Audio: quiet room tone, one page turn, no music. Pale oak, matte paper, natural skin.")
    s = {"scene": "s1", "duration": 8, "refs": 2, "prompt": p, "character": who, "dialogue": "Burada kendimi evimde hissediyorum.", "dialogue_lang": "tr", "speech_plan": "tts-lipsync"}
    assert m.craft([s, {**s, "scene": "s2"}], {}) == []
    rules = {x["rule"] for x in m.craft([{**s, "speech_plan": ""}, {**s, "refs": 0, "chain": "yes", "first_frame": "b.png"}], {})}
    assert rules == {"speech_plan", "character_without_reference", "chain_broken"}
