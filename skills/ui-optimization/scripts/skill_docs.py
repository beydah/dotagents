#!/usr/bin/env python3
"""Read one section of a reference, and validate a filled ui-report.

  section <file>#<id>   print that section with its sub-sections as plain text (the references hold
                        600 KB; reading one section costs a few KB). `section <file>` lists the ids.
  report <file.toon>    check a filled templates/ui-report.toon: exactly 5 library picks with an
                        action, `reuse` names the existing component, one primitive layer, evidence on
                        every confirmed finding, no new drift after a build.
Status: ok | fail | error.
"""
import argparse, functools, json, sys, tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
REFS = SKILL / "references"
TEMPLATE = SKILL / "templates" / "ui-report.toon"
ACTIONS = {"reuse", "use-installed", "add", "pattern"}
MODES = {"build", "diff-review", "full-audit"}


def toon():
    folder = SKILL.parent / "welcome" / "scripts"
    if not (folder / "_toon.py").is_file():
        raise RuntimeError("TOON codec missing: sync the welcome skill next to this one (welcome/scripts/_toon.py).")
    sys.path.insert(0, str(folder))
    try:
        import _toon
        return _toon
    finally:
        sys.path.pop(0)


@functools.lru_cache(maxsize=8)
def load_reference(path):
    return toon().load(path)


def section(ref):
    name, _, sid = ref.replace("references/", "").partition("#")
    path = REFS / (name if name.endswith(".toon") else name + ".toon")
    if not path.is_file():
        return {"status": "error", "error": f"unknown reference {name!r}; use one of {sorted(p.stem for p in REFS.glob('*.toon'))}"}
    data = load_reference(path)
    secs = data["sections"]
    if not sid:
        return {"status": "ok", "file": path.name, "purpose": data.get("purpose", ""), "sections": [s["id"] for s in secs if s["level"] <= 2]}
    at = next((i for i, s in enumerate(secs) if s["id"] == sid), None)
    if at is None:
        near = [s["id"] for s in secs if sid.split("-")[0] in s["id"]][:12]
        return {"status": "error", "error": f"no section {sid!r} in {path.name}", "near": near}
    block = [secs[at]]
    for s in secs[at + 1:]:
        if s["level"] <= secs[at]["level"]:
            break
        block.append(s)
    out = []
    for s in block:
        out.append("\n" + "#" * min(s["level"], 6) + " " + s["heading"])
        number = 0
        for it in (i for i in data["items"] if i["section"] == s["id"]):
            kind, text = it["kind"], str(it["text"])
            number = number + 1 if kind == "ol" else 0
            if kind.startswith("code"):
                out.append("```" + kind.partition(":")[2] + "\n" + text + "\n```")
            elif kind[:2] in ("li", "ol"):
                indent = "  " * (int(kind[2:]) - 1 if kind[2:].isdigit() else 0)
                out.append(f"{indent}{str(number) + '.' if kind == 'ol' else '-'} {text}")
            elif kind in ("table-head", "row"):
                out.append("| " + text + " |")
            else:
                out.append(text)
    return {"status": "ok", "file": path.name, "id": sid, "text": "\n".join(out).strip()}


def report(path):
    p = Path(path)
    if not p.is_file():
        return {"status": "error", "error": f"file not found: {p}"}
    T = toon()
    try:
        data = T.load(p)
    except Exception as e:  # noqa: BLE001
        return {"status": "error", "error": f"invalid TOON: {e}"}
    bad = [f"missing key: {k}" for k in T.load(TEMPLATE) if k not in data]
    mode = data.get("mode")
    if mode not in MODES:
        bad.append(f"mode must be one of {sorted(MODES)} (how you worked, not the kind of page)")
    opts = [o for o in data.get("options") or [] if isinstance(o, dict)]
    if len(opts) != 5:
        bad.append(f"options must list exactly 5 picks, found {len(opts)}")
    for o in opts:
        if o.get("action") not in ACTIONS:
            bad.append(f"{o.get('library')}: action must be one of {sorted(ACTIONS)}")
        if o.get("action") == "reuse" and not str(o.get("existing") or "").strip():
            bad.append(f"{o.get('library')}: `reuse` must name the existing component")
    active = {o.get("library") for o in opts if o.get("action") in ("add", "use-installed")}
    if {"Radix", "Base UI"} <= active:
        bad.append("Radix and Base UI both installed: keep one primitive layer")
    added = {o.get("library") for o in opts if o.get("action") == "add"}
    names = " ".join(map(str, data.get("added_dependencies") or [])).lower()
    if names and not added:
        bad.append("added_dependencies lists a package but no pick is marked add")
    cons = data.get("consistency") if isinstance(data.get("consistency"), dict) else {}
    if cons.get("status") not in ("ok", "warn", "fail", "not-run"):
        bad.append("consistency.status: copy it from `ui_consistency.py check` (or not-run with the reason in not_checked)")
    if cons.get("status") == "not-run" and not data.get("not_checked"):
        bad.append("consistency was not run: say why in not_checked")
    if mode == "build" and cons.get("new_errors") not in (0, "0") and cons.get("status") != "not-run":
        bad.append("a build is not done while check reports new_errors")
    for f in data.get("findings") or []:
        if not isinstance(f, dict) or not str(f.get("location") or "").strip() or not str(f.get("evidence") or "").strip():
            bad.append(f"finding {f.get('id') if isinstance(f, dict) else f}: location and evidence are required")
        elif f.get("status") not in ("confirmed", "needs-validation", "rejected"):
            bad.append(f"finding {f.get('id')}: status must be confirmed, needs-validation or rejected")
    if not str(data.get("decision") or "").strip():
        bad.append("decision is empty")
    return {"status": "fail" if bad else "ok", "file": str(p), "problems": bad}


def selftest():
    assert "text" in section("consistency-and-libraries#reuse-ladder")
    assert section("nope")["status"] == "error" and section("design-foundations#nope")["status"] == "error"
    assert report(TEMPLATE)["status"] == "fail"
    with tempfile.TemporaryDirectory() as d:
        f = Path(d, "r.toon")
        f.write_text("a[3]: x,y\n", encoding="utf-8")
        assert report(f)["status"] == "error"
    return {"status": "ok", "selftest": "passed"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("command", nargs="?", choices=["section", "report"])
    ap.add_argument("target", nargs="?")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if a.selftest:
        r = selftest()
    elif not a.command or not a.target:
        r = {"status": "error", "error": "use: section <file>#<id> | report <file.toon>"}
    else:
        r = section(a.target) if a.command == "section" else report(a.target)
    if a.json or "text" not in r:
        print(json.dumps(r, ensure_ascii=False, indent=None if a.json else 1))
    else:
        print(r["text"])
    return 0 if r["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
