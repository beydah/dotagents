import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
TOOL = Path(__file__).resolve().parents[1] / "tools" / "skill_parity_check.py"


def load():
    spec = importlib.util.spec_from_file_location("skill_parity_check", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def cli(*args):
    r = subprocess.run([sys.executable, str(TOOL), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout


def write_skill(root, name, fm_name=None, desc="does things"):
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "SKILL.md").write_text(f"---\nname: {fm_name or name}\ndescription: {desc}\n---\nbody\n", encoding="utf-8")
    return d


def test_frontmatter_parser_handles_folded_description():
    mod = load()
    fm = mod.parse_frontmatter("---\nname: x\ndescription: >\n  first\n  second\n---\nbody")
    assert fm == {"name": "x", "description": "first second"}


def test_valid_skill_passes_and_missing_install_warns(tmp_path):
    mod = load()
    write_skill(tmp_path / "skills", "welcome")
    res = mod.check(tmp_path / "skills", tmp_path / "home", ("welcome",))
    assert res["status"] == "warn" and not res["issues"]


def test_name_mismatch_and_empty_description_fail(tmp_path):
    mod = load()
    write_skill(tmp_path / "skills", "sup", fm_name="other", desc="")
    res = mod.check(tmp_path / "skills", tmp_path / "home", ("sup",))
    assert res["status"] == "fail"
    assert any("!= folder" in i for i in res["issues"]) and any("description" in i for i in res["issues"])


def test_installed_drift_detected_and_identical_copy_passes(tmp_path):
    mod = load()
    d = write_skill(tmp_path / "skills", "goodbye")
    inst = tmp_path / "home" / ".claude" / "skills" / "goodbye"
    inst.mkdir(parents=True)
    (inst / "SKILL.md").write_bytes((d / "SKILL.md").read_bytes())
    assert mod.check(tmp_path / "skills", tmp_path / "home", ("goodbye",))["status"] == "pass"
    (inst / "SKILL.md").write_text("changed", encoding="utf-8")
    res = mod.check(tmp_path / "skills", tmp_path / "home", ("goodbye",))
    assert res["status"] == "fail" and res["skills"][0]["installed"]["claude"] == "drift"


def test_require_all_and_cli_json(tmp_path):
    (tmp_path / "skills").mkdir()
    code, out = cli("--skills-dir", tmp_path / "skills", "--home", tmp_path, "--require-all", "--json")
    data = json.loads(out)
    assert code == 1 and data["status"] == "fail" and len(data["skills"]) == len(mod.CANONICAL_SKILLS) if (mod := load()) else False
    assert "ui-optimization" in {s["skill"] for s in data["skills"]}


def test_synced_folders_drift_and_state_rules(tmp_path):
    mod = load()
    d = write_skill(tmp_path / "skills", "sup")
    (d / "tests").mkdir()
    (d / "tests" / "test_a.py").write_text("x", encoding="utf-8")
    inst = tmp_path / "home" / ".codex" / "skills" / "sup"
    inst.mkdir(parents=True)
    (inst / "SKILL.md").write_bytes((d / "SKILL.md").read_bytes())
    res = mod.check(tmp_path / "skills", tmp_path / "home", ("sup",))
    assert res["status"] == "fail" and res["skills"][0]["installed"]["codex"] == "drift"
    (inst / "tests").mkdir()
    (inst / "tests" / "test_a.py").write_text("x", encoding="utf-8")
    (inst / "state").mkdir()
    res = mod.check(tmp_path / "skills", tmp_path / "home", ("sup",))
    assert res["status"] == "warn" and any("leftover state/" in w for w in res["warnings"])
    (d / "state").mkdir()
    assert any("retired state/" in i for i in mod.check(tmp_path / "skills", tmp_path / "home", ("sup",))["issues"])
