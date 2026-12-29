import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "samples.py"


def load():
    spec = importlib.util.spec_from_file_location("mg_samples", SCRIPT)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def test_selftest():
    p = subprocess.run([sys.executable, str(SCRIPT), "--selftest", "--json"], capture_output=True, text=True)
    assert p.returncode == 0 and json.loads(p.stdout.strip().splitlines()[-1])["status"] == "ok"


def test_missing_pack_is_reported_not_downloaded(tmp_path, monkeypatch):
    monkeypatch.setenv("MUSIC_GEN_HOME", str(tmp_path / "none"))
    m = load(); st = m.status(m.manifest())
    assert st["status"] != "ok" and not (tmp_path / "none").exists()


def test_sources_are_pinned_and_free():
    m = load(); man = m.manifest()
    assert all(len(r["sha"]) == 40 and "CC0" in r["licence"] for r in man["repos"])
    assert m.credits(man, {man["repos"][0]["id"]})
