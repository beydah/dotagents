import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
TOOL = Path(__file__).resolve().parents[1] / "tools" / "role_contract_audit.py"


def load():
    spec = importlib.util.spec_from_file_location("role_contract_audit", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def cli(*args):
    r = subprocess.run([sys.executable, str(TOOL), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout


def make_role(root, name="01_product-manager", skip=(), memory="## 2026-01-01\n- a\n## 2026-02-01\n- b\n"):
    role = root / ".agents" / "roles" / name
    role.mkdir(parents=True)
    contents = {"AGENT.md": "# Agent", "RULES.md": "- rule one", "KNOWLEDGE.md": "k", "MEMORY.md": memory, "TASKS.md": "- [ ] t"}
    for f, c in contents.items():
        if f not in skip:
            (role / f).write_text(c, encoding="utf-8")
    return role


def test_valid_role_passes(tmp_path):
    mod = load()
    make_role(tmp_path)
    res = mod.audit(tmp_path)
    assert res["status"] == "pass" and res["checked_roles"] == ["01_product-manager"]


def test_missing_and_empty_files_fail(tmp_path):
    mod = load()
    role = make_role(tmp_path, skip=("TASKS.md",))
    (role / "RULES.md").write_text("  \n", encoding="utf-8")
    res = mod.audit(tmp_path)
    assert res["status"] == "fail"
    assert any("missing TASKS.md" in i for i in res["issues"]) and any("empty RULES.md" in i for i in res["issues"])


def test_forbidden_legacy_file_is_case_insensitive(tmp_path):
    mod = load()
    role = make_role(tmp_path)
    (role / "Readme.MD").write_text("x", encoding="utf-8")
    assert any("forbidden" in i for i in mod.audit(tmp_path)["issues"])


def test_memory_order_and_name_pattern_warn(tmp_path):
    mod = load()
    make_role(tmp_path, name="PM", memory="## 2026-05-01\n## 2026-01-01\n")
    res = mod.audit(tmp_path)
    assert res["status"] == "warn"
    assert any("chronological" in w for w in res["warnings"]) and any("NN_kebab-name" in w for w in res["warnings"])


def test_missing_roles_dir_fails_via_cli(tmp_path):
    code, out = cli("--root", tmp_path / "nothing", "--json")
    assert code == 1 and json.loads(out)["status"] == "fail"
