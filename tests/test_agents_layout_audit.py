import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
TOOL = Path(__file__).resolve().parents[1] / "tools" / "agents_layout_audit.py"


def load():
    spec = importlib.util.spec_from_file_location("agents_layout_audit", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def cli(*args):
    r = subprocess.run([sys.executable, str(TOOL), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout


def build(root):
    (root / "skills" / "welcome").mkdir(parents=True)
    (root / "skills" / "welcome" / "SKILL.md").write_text("x", encoding="utf-8")
    (root / "tools").mkdir()
    (root / "tests").mkdir()
    (root / "roles" / "01_pm").mkdir(parents=True)
    (root / "flows").mkdir()
    return root


def test_clean_layout_passes(tmp_path):
    mod = load()
    res = mod.audit(build(tmp_path / ".agents"))
    assert res["status"] == "pass", res["findings"]


def test_accepts_project_root_containing_agents(tmp_path):
    mod = load()
    build(tmp_path / ".agents")
    assert mod.audit(tmp_path)["agents_dir"].endswith(".agents")


def test_misplaced_tests_and_singular_output_fail(tmp_path):
    mod = load()
    a = build(tmp_path / ".agents")
    (a / "tools" / "tests").mkdir()
    (a / "skills" / "welcome" / "output").mkdir()
    types = {f["type"] for f in mod.audit(a)["findings"]}
    assert {"misplaced_tests", "singular_output"} <= types


def test_missing_skill_md_bad_names_and_non_markdown_flow(tmp_path):
    mod = load()
    a = build(tmp_path / ".agents")
    (a / "skills" / "empty").mkdir()
    (a / "tools" / "BadName.py").write_text("", encoding="utf-8")
    (a / "tests" / "check_x.py").write_text("", encoding="utf-8")
    (a / "flows" / "f.txt").write_text("", encoding="utf-8")
    res = mod.audit(a)
    types = [f["type"] for f in res["findings"]]
    assert res["status"] == "fail"
    assert "skill_without_skill_md" in types and types.count("bad_name") == 2 and "flow_not_markdown" in types


def test_unknown_top_level_warns_and_cli_contract(tmp_path):
    a = build(tmp_path / ".agents")
    (a / "stuff").mkdir()
    code, out = cli("--root", a, "--json")
    data = json.loads(out)
    assert code == 0 and data["status"] == "warn" and data["findings"][0]["type"] == "unknown_top_level"
