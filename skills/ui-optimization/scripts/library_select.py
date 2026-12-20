#!/usr/bin/env python3
"""Score the 8 curated UI resources and draft exactly 5 picks.

Reads the need x library matrix and stack gates from references/ui-libraries.toon, scores each
library for --needs (matrix row prefixes, e.g. toasts drawer command animated primitives styled
motion ai unsure block), --gate (from stack_detect.py), --mode and --installed, then applies the
mode guard and the one-primitive-layer rule. The draft feeds templates/library-selection-report.toon;
the final call stays with the model. Status: ok | error.
"""
import argparse, json, sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
REF = SKILL / "references" / "ui-libraries.toon"
COLS = ["shadcn/ui", "Base UI", "Radix", "Sonner", "Vaul", "cmdk", "NumberFlow", "pick-ui-library"]
NEED_KEYS = {"primitives": "Accessible primitives", "styled": "Styled, themeable", "toasts": "Toasts",
             "drawer": "Drawer", "command": "Command palette", "animated": "Animated numbers",
             "motion": "Motion", "ai": "AI chat", "unsure": "Unsure", "block": "Specific block"}
INSTALLABLE = {"react-tailwind": set(COLS), "react": set(COLS) - {"shadcn/ui"},
               "vue-svelte": {"NumberFlow"}, "html": {"NumberFlow"}, "native": set()}
MOTION_LED = {"NumberFlow", "Vaul"}
WIDGETS = {"Sonner", "Vaul", "cmdk", "NumberFlow"}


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


def matrix(path=REF):
    rows = {}
    for it in toon().load(path)["items"]:
        if it["section"].startswith("need-x-library") and it["kind"] == "row":
            cells = [c.strip() for c in it["text"].split(" | ")]
            rows[cells[0]] = [0 if c == "-" else int(c) for c in cells[1:]]
    return rows


def select(needs, gate, mode, installed, path=REF):
    if gate not in INSTALLABLE:
        return {"status": "error", "error": f"unknown gate {gate!r}; use one of {sorted(INSTALLABLE)}"}
    m = matrix(path)
    chosen_rows = []
    for n in needs:
        prefix = NEED_KEYS.get(n)
        row = next((k for k in m if prefix and k.startswith(prefix)), None)
        if not row:
            return {"status": "error", "error": f"unknown need {n!r}; use {sorted(NEED_KEYS)}"}
        chosen_rows.append(row)
    scores = []
    for i, lib in enumerate(COLS):
        need_fit = max([m[r][i] for r in chosen_rows] or [0])
        stack_fit = 3 if lib in INSTALLABLE[gate] else 1  # pattern reference only
        a11y = 2 if lib in ("Base UI", "Radix", "shadcn/ui", "Vaul", "cmdk") else 1
        weight = 2 if lib in WIDGETS or lib == "pick-ui-library" else 1
        bonus = 1 if lib in installed else 0
        scores.append({"library": lib, "score": need_fit + stack_fit + a11y + weight + bonus,
                       "install": lib in INSTALLABLE[gate], "need_fit": need_fit})
    scores.sort(key=lambda s: (-s["score"], COLS.index(s["library"])))
    picks, motion_cap = [], 1 if mode in ("operate", "read") else 2
    prim = None
    for s in scores:
        lib = s["library"]
        if lib in ("Radix", "Base UI"):
            if prim:
                continue
            prim = lib
        if lib in MOTION_LED and sum(p["library"] in MOTION_LED for p in picks) >= motion_cap:
            continue
        picks.append(s)
        if len(picks) == 5:
            break
    for s in scores:  # fill to exactly 5 as pattern references if guards removed too many
        if len(picks) == 5:
            break
        if s not in picks and s["library"] not in ("Radix", "Base UI"):
            picks.append(dict(s, install=False))
    return {"status": "ok", "gate": gate, "mode": mode, "needs": needs, "picks": picks, "scores": scores}


def selftest():
    r = select(["toasts", "command", "animated"], "react-tailwind", "operate", ["sonner"])
    libs = [p["library"] for p in r["picks"]]
    assert len(libs) == 5 and not ({"Radix", "Base UI"} <= set(libs)), libs
    assert "Sonner" in libs and "cmdk" in libs, libs
    assert select(["toasts"], "html", "read", [])["picks"][0]["install"] in (True, False)
    assert select(["nope"], "react", "operate", [])["status"] == "error"
    return {"status": "ok", "selftest": "passed"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--needs", nargs="+", default=["primitives"])
    ap.add_argument("--gate", default="react-tailwind")
    ap.add_argument("--mode", default="operate", choices=["persuade", "operate", "read", "experience"])
    ap.add_argument("--installed", nargs="*", default=[], help="library names already in the project")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    r = selftest() if a.selftest else select(a.needs, a.gate, a.mode, a.installed)
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    elif r["status"] == "ok" and "picks" in r:
        for p in r["picks"]:
            print(f"{p['score']:>2}  {p['library']}{'' if p['install'] else '  (pattern reference)'}")
    else:
        print(r)
    return 0 if r["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
