import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
TOOL = Path(__file__).resolve().parents[1] / "tools" / "privacy_guard_audit.py"


def load():
    spec = importlib.util.spec_from_file_location("privacy_guard_audit", TOOL)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def cli(*args):
    r = subprocess.run([sys.executable, str(TOOL), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return r.returncode, r.stdout
import shutil


# Fake credentials are assembled at runtime so this file itself stays clean.
AWS = "AKIA" + "ABCDEFGHIJKLMNOP"
GH = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
DOMAIN = "corp-private" + ".net"
WIN_PATH ="C:" + "\\Users\\" + "someone\\project"


def write(root, rel, text):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_clean_repo_passes(tmp_path):
    mod = load()
    write(tmp_path, "README.md", "Contact: team@example.com\n")
    write(tmp_path, "tool.py", "print('hello')\n")
    assert mod.audit(tmp_path)["status"] == "pass"


def test_secrets_fail_without_echoing_values(tmp_path):
    mod = load()
    write(tmp_path, "cfg.txt", f"key = {AWS}\ntoken {GH}\npassword = \"{'x' * 20}\"\n")
    res = mod.audit(tmp_path)
    rules = {f["rule"] for f in res["findings"]}
    assert res["status"] == "fail" and {"cloud-key", "assignment"} <= rules
    blob = json.dumps(res)
    assert AWS not in blob and GH not in blob


def test_sensitive_files_flagged_but_examples_allowed(tmp_path):
    mod = load()
    write(tmp_path, ".env", "A=1\n")
    write(tmp_path, ".env.example", "A=\n")
    write(tmp_path, "keys/id_rsa", "x\n")
    write(tmp_path, "docs/secrets.md", "about secrets\n")
    flagged = {f["file"] for f in mod.audit(tmp_path)["findings"] if f["rule"] == "sensitive-file"}
    assert flagged == {".env", "keys/id_rsa"}


def test_local_paths_emails_deny_terms_warn_and_ignore_marker(tmp_path):
    mod = load()
    write(tmp_path, "notes.md", f"see {WIN_PATH}\nmail jane@{DOMAIN}\nProject Falcon is secret\n"
                                f"{WIN_PATH} privacy-ignore\n")
    res = mod.audit(tmp_path, ["falcon"])
    assert res["status"] == "warn"
    assert sorted(f["rule"] for f in res["findings"]) == ["deny-term", "email", "local-path"]


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
def test_git_ignored_files_are_not_scanned_and_gitignore_checked(tmp_path):
    mod = load()
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True, capture_output=True)
    write(tmp_path, ".gitignore", ".env\nlocal/\n")
    write(tmp_path, ".env", "SECRET=1\n")
    write(tmp_path, "local/leak.txt", f"{AWS}\n")
    write(tmp_path, "ok.txt", "fine\n")
    res = mod.audit(tmp_path)
    assert res["status"] == "pass", res["findings"]
    (tmp_path / ".gitignore").write_text("local/\n", encoding="utf-8")
    assert any(f["rule"] == "gitignore" for f in mod.audit(tmp_path)["findings"])


def test_placeholder_domain_matching_respects_label_boundary(tmp_path):
    mod = load()
    write(tmp_path, "notes.md", "team@example.com\nteam@sub.example.com\nteam@notexample.com\n")  # privacy-ignore: fixture
    findings = mod.audit(tmp_path)["findings"]
    assert [(f["rule"], f["line"]) for f in findings] == [("email", 3)]
