import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
S = Path(__file__).resolve().parents[1] / "scripts"


def run(script, *args):
    p = subprocess.run([sys.executable, str(S / script), *args, "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def test_selftest():
    rc, out = run("leak_check.py", "--selftest")
    assert rc == 0 and out["status"] == "ok"

def test_detects_placeholder(tmp_path):
    f = tmp_path / "d.md"
    f.write_text("Intro text. TODO fill this [placeholder]", encoding="utf-8")
    rc, out = run("leak_check.py", "--file", str(f))
    assert out["status"] == "fail" and out["total_hits"] >= 1


def test_no_file_fails():
    rc, out = run("leak_check.py")
    assert rc == 1 and out["status"] == "fail"


def test_lock_fails_after_a_late_edit(tmp_path):
    draft, judge, target = tmp_path / "draft.md", tmp_path / "judge.toon", tmp_path / "lock.json"
    draft.write_text("Approved text.\n", encoding="utf-8")
    judge.write_text("seo: 90\n", encoding="utf-8")
    files = ("--file", str(draft), "--file", str(judge), "--lock", str(target))
    assert run("leak_check.py", *files)[1]["written"] is False and not target.exists()
    assert run("leak_check.py", *files, "--write")[0] == 0
    assert run("leak_check.py", "--verify", str(target))[0] == 0
    draft.write_text("Approved text, then edited.\n", encoding="utf-8")
    rc, out = run("leak_check.py", "--verify", str(target))
    assert rc == 1 and "changed" in out["files"].values()
