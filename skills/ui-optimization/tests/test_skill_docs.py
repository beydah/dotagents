import contextlib, io, json, re, subprocess, sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.static
SKILL = Path(__file__).resolve().parents[1]
PICKS = "\n".join(f'  {n},{a},{e},"x"' for n, a, e in [("shadcn/ui", "reuse", "Button (ui/button.tsx)"), ("Radix", "use-installed", '""'),
                                                      ("Sonner", "pattern", '""'), ("cmdk", "pattern", '""'), ("NumberFlow", "pattern", '""')])
REPORT = f"""kind: ui-report
date: 2026-01-01
page: /fiyat
mode: build
surface: operate
viewports[1]: 375x812
consistency:
  status: warn
  new_errors: 0
  old_warnings: 12
  exceptions: 0
  adoption: "86"
findings: []
options[5]{{library,action,existing,change}}:
{PICKS}
added_dependencies: []
checks:
  keyboard: ok
fixes: []
merge_proposal: []
not_checked: []
decision: hazir
"""


def cli(*args):
    """Real process, once per file; the other tests call main() directly and stay fast."""
    p = subprocess.run([sys.executable, str(SKILL / "scripts" / "skill_docs.py"), *map(str, args), "--json"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads(p.stdout)


def run(*args):
    sys.path.insert(0, str(SKILL / "scripts"))
    try:
        import skill_docs as tool
    finally:
        sys.path.pop(0)
    out, argv = io.StringIO(), sys.argv
    sys.argv = ["skill_docs.py", *map(str, args), "--json"]
    try:
        with contextlib.redirect_stdout(out):
            code = tool.main()
    finally:
        sys.argv = argv
    return code, json.loads(out.getvalue())


def check(tmp_path, text):
    f = tmp_path / "r.toon"
    f.write_text(text, encoding="utf-8")
    return run("report", f)


def test_selftest():
    code, out = cli("--selftest")
    assert code == 0 and out["status"] == "ok"


def test_every_section_named_in_skill_md_resolves():
    """SKILL.md is the router: a renamed section must fail here, not in front of an agent."""
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    refs = set(re.findall(r"`([a-z-]+#[a-z-]+)`", text))
    for name, cells in re.findall(r"\| `references/([a-z-]+)\.toon` \| (.*?) \|\n", text):
        refs |= {f"{name}#{c.strip()}" for c in re.split(r"[,;]", re.sub(r"\(.*?\)", "", cells)) if c.strip()}
    assert len(refs) > 45
    for ref in sorted(refs):
        code, out = run("section", ref)
        assert code == 0 and len(out["text"]) > 40, (ref, out)


def test_unknown_section_suggests():
    code, out = run("section", "consistency-and-libraries#reuse")
    assert code == 1 and "reuse-ladder" in out["near"]


def test_good_report_passes(tmp_path):
    code, out = check(tmp_path, REPORT)
    assert code == 0, out


@pytest.mark.parametrize("old,new,problem", [
    ("reuse,Button (ui/button.tsx)", 'reuse,""', "must name the existing component"),
    ("new_errors: 0", "new_errors: 2", "not done"),
    ("  status: warn", "  status: not-run", "not_checked"),
    ("added_dependencies: []", "added_dependencies[1]: sonner@2", "no pick is marked add"),
    ("Sonner,pattern", "Base UI,add", "one primitive layer"),
    ("findings: []", 'findings[1]{id,status,location,evidence}:\n  F1,confirmed,"",x', "location and evidence"),
    ("decision: hazir", 'decision: ""', "decision is empty"),
])
def test_bad_reports_fail(tmp_path, old, new, problem):
    assert old in REPORT
    code, out = check(tmp_path, REPORT.replace(old, new))
    assert code == 1 and any(problem in p for p in out["problems"]), out


def test_four_picks_fail(tmp_path):
    text = REPORT.replace("options[5]", "options[4]").replace(PICKS, "\n".join(PICKS.splitlines()[:4]))
    code, out = check(tmp_path, text)
    assert code == 1 and any("exactly 5" in p for p in out["problems"])
