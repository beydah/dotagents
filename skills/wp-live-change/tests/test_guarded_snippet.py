import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def run(name, *args):
    r = subprocess.run([sys.executable, str(SCRIPTS / name), *args], capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout)


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)


def test_selftest():
    code, res = run("guarded_snippet.py", "--selftest", "--json")
    assert code == 0 and res["status"] == "ok"


def test_generate_dry_run_contract(tmp_path):
    body = tmp_path / "b.php"; body.write_text("$result['after'] = 1;\n", encoding="utf-8")
    code, res = run("guarded_snippet.py", "generate", "--prefix", "acme", "--body", str(body), "--out", str(tmp_path), "--json")
    assert code == 0 and res["status"] == "ok" and res["written"] is False and res["lint"]["status"] == "pass"


def test_render_mu_plugin_from_toon_template(tmp_path):
    out = tmp_path / "mu.php"
    code, res = run("guarded_snippet.py", "render", "mu-plugin", "--set", "PREFIX=acme", "--set", "PURPOSE=x",
                    "--set", "VERSION=1", "--out", str(out), "--write", "--json")
    assert code == 0 and res["unfilled"] == [] and "acme_mu_boot" in out.read_text(encoding="utf-8")


def test_lint_flags_unguarded_risky_snippet(tmp_path):
    # Built at runtime so the test file itself carries no risky-call pattern.
    risky = "file_put_" + "contents"
    bad = tmp_path / "bad.php"; bad.write_text(f"<?php {risky}('x', 'y');\n", encoding="utf-8")
    code, res = run("guarded_snippet.py", "lint", str(bad), "--json")
    assert code == 1 and res["status"] == "fail" and "file write" in res["risky_calls"]
