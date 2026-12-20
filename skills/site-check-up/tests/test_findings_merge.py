import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
SCRIPT = SKILL / "scripts" / "findings_merge.py"


def run(*args):
    p = subprocess.run([sys.executable, str(SCRIPT), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def module():
    spec = importlib.util.spec_from_file_location("findings_merge", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_selftest():
    code, out = run("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_json_status_contract_missing_args():
    code, out = run()
    assert code == 1 and out["status"] == "error" and "error" in out


def test_merges_toon_review_into_findings_toon(tmp_path):
    mod = module()
    review = mod.read_data(SKILL / "templates" / "review-schema.toon")
    review["sites"] = {"main": review["sites"]["<site>"]}
    mod.write_data(tmp_path / "review-1.toon", review)
    code, out = run("--dir", str(tmp_path))
    assert code == 0 and out["output"].endswith("findings.toon")
    data = mod.read_data(tmp_path / "findings.toon")
    types = {f["type"] for f in data["sites"]["main"]["findings"]}
    assert {"visual", "spelling"} <= types


def test_missing_dir_errors(tmp_path):
    code, out = run("--dir", str(tmp_path / "missing"))
    assert code == 1 and out["status"] == "error"
