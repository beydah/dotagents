import json, subprocess, sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def run(name, *args):
    p = subprocess.run([sys.executable, str(SCRIPTS / f"{name}.py"), *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, (json.loads(p.stdout) if "--json" in args else p.stdout)


def test_selftest():
    code, out = run("report_check", "--selftest", "--json")
    assert code == 0 and out["status"] == "ok"
TPL = SCRIPTS.parent / "templates"


def test_template_keys():
    code, out = run("report_check", TPL / "ui-review-report.toon", "--template", "--json")
    assert code == 0 and out["status"] == "ok" and out["kind"] == "ui-review"


def test_filled_selection(tmp_path):
    f = tmp_path / "r.toon"
    f.write_text('component: dialog\noptions[5]: shadcn/ui,Base UI,Sonner,cmdk,NumberFlow\nlicense: MIT\n'
                 'accessibility: ok\nbundle_size: small\ndecision: ship\n', encoding="utf-8")
    code, out = run("report_check", f, "--json")
    assert code == 0 and out["status"] == "ok"


def test_four_picks_fail(tmp_path):
    f = tmp_path / "r.toon"
    f.write_text('component: x\noptions[4]: a,b,c,d\nlicense: x\naccessibility: x\nbundle_size: x\ndecision: x\n', encoding="utf-8")
    code, out = run("report_check", f, "--json")
    assert code == 1 and any("exactly 5" in p for p in out["problems"])
