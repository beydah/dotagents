#!/usr/bin/env python3
"""Validate a filled ui-optimization report (library selection or UI review) in TOON.

Kind is taken from --kind or guessed from the keys. library-selection: the template's keys,
`options` holds exactly 5 picks, Radix and Base UI are not both installed, `decision` is filled.
ui-review: `page` and `viewports` set, every finding has text. Template files themselves (empty
values) pass only with --template. Status: ok | fail | error.
"""
import argparse, json, sys, tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
TPL = {"library-selection": SKILL / "templates" / "library-selection-report.toon",
       "ui-review": SKILL / "templates" / "ui-review-report.toon"}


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


def check(path, kind=None, template=False):
    p = Path(path)
    if not p.is_file():
        return {"status": "error", "error": f"file not found: {p}"}
    T = toon()
    try:
        data = T.load(p)
    except Exception as e:  # noqa: BLE001
        return {"status": "error", "error": f"invalid TOON: {e}"}
    kind = kind or ("library-selection" if "options" in data else "ui-review" if "viewports" in data else None)
    if kind not in TPL:
        return {"status": "error", "error": "cannot tell report kind; pass --kind"}
    want = set(T.load(TPL[kind]))
    problems = [f"missing key: {k}" for k in sorted(want - set(data))]
    if not template:
        if kind == "library-selection":
            opts = data.get("options") or []
            names = [o.get("library", o) if isinstance(o, dict) else o for o in opts]
            if len(names) != 5:
                problems.append(f"options must list exactly 5 picks, found {len(names)}")
            if {"Radix", "Base UI"} <= set(map(str, names)):
                problems.append("Radix and Base UI both picked: keep one primitive layer")
            if not str(data.get("decision", "")).strip():
                problems.append("decision is empty")
        else:
            if not str(data.get("page", "")).strip():
                problems.append("page is empty")
            if not data.get("viewports"):
                problems.append("viewports is empty")
            for i, f in enumerate(data.get("findings") or []):
                if isinstance(f, dict) and not any(str(v).strip() for v in f.values()):
                    problems.append(f"finding {i} is empty")
    return {"status": "fail" if problems else "ok", "file": str(p), "kind": kind, "problems": problems}


def selftest():
    for k, t in TPL.items():
        assert check(t, k, template=True)["status"] == "ok", k
        assert check(t, k)["status"] == "fail", k
    with tempfile.TemporaryDirectory() as d:
        f = Path(d, "r.toon")
        f.write_text(toon().dumps({"component": "x", "options": ["shadcn/ui", "Radix", "Sonner", "cmdk", "NumberFlow"],
                                   "license": "MIT", "accessibility": "ok", "bundle_size": "s", "decision": "go"}), encoding="utf-8")
        assert check(f)["status"] == "ok"
        f.write_text("a: [", encoding="utf-8")
        assert check(f)["status"] == "error"
    return {"status": "ok", "selftest": "passed"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?")
    ap.add_argument("--kind", choices=sorted(TPL))
    ap.add_argument("--template", action="store_true", help="only check the keys (empty values allowed)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        r = selftest()
    elif not a.file:
        r = {"status": "error", "error": "give a report file"}
    else:
        r = check(a.file, a.kind, a.template)
    print(json.dumps(r, ensure_ascii=False) if a.json else "\n".join(f"{k}: {v}" for k, v in r.items()))
    return 0 if r["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
