#!/usr/bin/env python3
"""Detect the stack, score the 8 curated UI resources and draft exactly 5 picks, reuse first.

With --root it reads package.json, tailwind/CSS, tsconfig and native markers, and looks for the
components the project already owns. Every pick carries an action: `reuse` (the project has its own
component for that job: change that one), `use-installed` (package is already a dependency), `add`
(new dependency, needs the user's yes) or `pattern` (study behavior, build with project tokens).
The need x library matrix and stack gates come from references/consistency-and-libraries.toon.
The draft fills `options` in templates/ui-report.toon; the final call stays with the model.
`add` is a proposal, not an installation. --write saves outputs/stack.toon. Status: ok | error.
"""
import argparse, json, sys, tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
REF = SKILL / "references" / "consistency-and-libraries.toon"
COLS = ["shadcn/ui", "Base UI", "Radix", "Sonner", "Vaul", "cmdk", "NumberFlow", "pick-ui-library"]
NEED_KEYS = {"primitives": "Accessible primitives", "styled": "Styled, themeable", "toasts": "Toasts",
             "drawer": "Drawer", "command": "Command palette", "animated": "Animated numbers",
             "motion": "Motion", "ai": "AI chat", "unsure": "Unsure", "block": "Specific block"}
ALIASES = {"toast": "toasts", "notification": "toasts", "dialog": "primitives", "modal": "primitives", "select": "primitives", "date": "primitives",
           "menu": "primitives", "tabs": "primitives", "popover": "primitives", "form": "styled", "button": "styled", "table": "styled", "card": "styled",
           "sheet": "drawer", "search": "command", "number": "animated"}
INSTALLABLE = {"react-tailwind": set(COLS), "react": set(COLS) - {"shadcn/ui"},
               "vue-svelte": {"NumberFlow"}, "html": {"NumberFlow"}, "native": set()}
MOTION_LED = {"NumberFlow", "Vaul"}
WIDGETS = {"Sonner", "Vaul", "cmdk", "NumberFlow"}
# library -> npm names, and the component families that make installing it pointless
PACKAGES = {"shadcn/ui": (), "Base UI": ("@base-ui/react",), "Radix": ("radix-ui", "@radix-ui/"), "Sonner": ("sonner",),
            "Vaul": ("vaul",), "cmdk": ("cmdk",), "NumberFlow": ("@number-flow/react",), "pick-ui-library": ()}
COVERS = {"shadcn/ui": ("button", "field", "card"), "Base UI": ("dialog", "field"), "Radix": ("dialog", "field"), "Sonner": ("toast",),
          "Vaul": ("drawer",), "cmdk": ("command",), "NumberFlow": ("number",), "pick-ui-library": ()}
WATCH = ["react", "react-dom", "next", "vite", "astro", "vue", "svelte", "radix-ui", "@base-ui/react",
         "motion", "framer-motion", "sonner", "vaul", "cmdk", "@number-flow/react", "tailwindcss"]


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


def detect(root):
    root = Path(root)
    if not root.is_dir():
        return {"status": "error", "error": f"root not found: {root}"}
    deps = {}
    pkg = root / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
        except ValueError as e:
            return {"status": "error", "error": f"package.json invalid: {e}"}
        for k in ("dependencies", "devDependencies", "peerDependencies"):
            deps.update(data.get(k) or {})
    found = sorted(d for d in deps if d in WATCH or d.startswith("@radix-ui/"))
    css_tw = any('@import "tailwindcss"' in p.read_text(encoding="utf-8", errors="ignore")
                 for p in list(root.glob("*.css")) + list(root.glob("src/**/*.css"))[:200])
    tailwind = "tailwindcss" in deps or any(root.glob("tailwind.config.*")) or css_tw
    react = "react" in deps
    native = any((root / m).exists() for m in ("ios", "android", "Package.swift", "build.gradle", "pubspec.yaml")) and not react
    if native:
        gate = "native"
    elif react and tailwind:
        gate = "react-tailwind"
    elif react:
        gate = "react"
    elif "vue" in deps or "svelte" in deps:
        gate = "vue-svelte"
    else:
        gate = "html"
    return {"status": "ok", "root": str(root), "gate": gate, "react": react, "tailwind": tailwind,
            "typescript": (root / "tsconfig.json").is_file(), "shadcn": (root / "components.json").is_file(),
            "primitives": [d for d in found if d.startswith("@radix-ui/") or d in ("radix-ui", "@base-ui/react")],
            "installed": found}


def own_components(root):
    """Shared components of the project, from the same detector the consistency check uses."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        import ui_consistency as ui
    finally:
        sys.path.pop(0)
    files, _ = ui.read_files(Path(root).resolve(), ui.IGNORE)
    return {fam: v[0] for fam, v in ui.find_components({n: ui.blank(t, ui.COMMENT) for n, t in files.items()}).items()}


def decide(pick, own, packages):
    lib, pick = pick["library"], dict(pick)
    installable = pick.pop("install")
    have = [f"{own[f]['name']} ({own[f]['file']})" for f in COVERS[lib] if f in own]
    if have:
        return dict(pick, action="reuse", existing="; ".join(have))
    if any(p == q or q.endswith("/") and p.startswith(q) for p in packages for q in PACKAGES[lib]) or lib == "shadcn/ui" and "components.json" in packages:
        return dict(pick, action="use-installed", existing="")
    wanted = installable and pick["need_fit"] >= 2 and lib != "pick-ui-library"  # below 2 nothing in the request calls for it
    return dict(pick, action="add" if wanted else "pattern", existing="")


def matrix(path=REF):
    rows = {}
    for it in toon().load(path)["items"]:
        if it["section"].startswith("need-x-library") and it["kind"] == "row":
            cells = [c.strip() for c in it["text"].split(" | ")]
            rows[cells[0]] = [0 if c == "-" else int(c) for c in cells[1:]]
    return rows


def select(needs, gate, mode, installed, path=REF, own=None, packages=()):
    if gate not in INSTALLABLE:
        return {"status": "error", "error": f"unknown gate {gate!r}; use one of {sorted(INSTALLABLE)}"}
    m = matrix(path)
    chosen_rows = []
    for n in needs:
        n = ALIASES.get(n, n)
        prefix = NEED_KEYS.get(n)
        row = next((k for k in m if prefix and k.startswith(prefix)), None)
        if not row:
            return {"status": "error", "error": f"unknown need {n!r}; use {sorted(NEED_KEYS)} or {sorted(ALIASES)}"}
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
    picks = [decide(p, own or {}, packages) for p in picks]
    return {"status": "ok", "gate": gate, "mode": mode, "needs": needs, "picks": picks, "scores": scores}


def from_root(root, needs, mode, installed):
    stack = detect(root)
    if stack["status"] != "ok":
        return stack
    packages = stack["installed"] + (["components.json"] if stack["shadcn"] else [])
    names = [lib for lib, pk in PACKAGES.items() if any(p == q or q.endswith("/") and p.startswith(q) for p in packages for q in pk)]
    return dict(select(needs, stack["gate"], mode, sorted(set(installed) | set(names)), own=own_components(root), packages=packages), stack=stack)


def selftest():
    r = select(["toasts", "command", "animated"], "react-tailwind", "operate", ["sonner"])
    libs = [p["library"] for p in r["picks"]]
    assert len(libs) == 5 and not ({"Radix", "Base UI"} <= set(libs)), libs
    assert "Sonner" in libs and "cmdk" in libs, libs
    assert "install" not in select(["toasts"], "html", "read", [])["picks"][0]
    assert select(["nope"], "react", "operate", [])["status"] == "error"
    own = {"toast": {"name": "Bildirim", "file": "ui/Bildirim.jsx"}}
    got = {p["library"]: p for p in select(["toasts"], "react", "operate", [], own=own)["picks"]}
    assert got["Sonner"]["action"] == "reuse" and "Bildirim" in got["Sonner"]["existing"], got["Sonner"]
    with tempfile.TemporaryDirectory() as t:
        Path(t, "package.json").write_text(json.dumps({"dependencies": {"react": "19", "sonner": "2"}, "devDependencies": {"tailwindcss": "4"}}), encoding="utf-8")
        r = from_root(t, ["toasts"], "operate", [])
        assert r["stack"]["gate"] == "react-tailwind" and next(p for p in r["picks"] if p["library"] == "Sonner")["action"] == "use-installed"
    return {"status": "ok", "selftest": "passed"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", help="project folder: detect stack and existing components (replaces --gate)")
    ap.add_argument("--write", action="store_true", help="with --root: save outputs/stack.toon")
    ap.add_argument("--needs", nargs="+", default=["primitives"], help=f"{sorted(NEED_KEYS)}; also {sorted(ALIASES)}")
    ap.add_argument("--gate", default="react-tailwind")
    ap.add_argument("--surface", "--mode", dest="mode", default="operate", choices=["persuade", "operate", "read", "experience"])
    ap.add_argument("--installed", nargs="*", default=[], help="library names already in the project")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    a.needs = [w for n in a.needs for w in n.split(",") if w]
    if a.selftest:
        r = selftest()
    elif a.root:
        r = from_root(a.root, a.needs, a.mode, a.installed)
        if a.write and r["status"] == "ok":
            toon().dump(r["stack"], SKILL / "outputs" / "stack.toon")
    else:
        r = select(a.needs, a.gate, a.mode, a.installed)
    if a.json:
        print(json.dumps(r, ensure_ascii=False))
    elif r["status"] == "ok" and "picks" in r:
        for p in r["picks"]:
            print(f"{p['score']:>2}  {p['library']:16} {p['action']:13} {p['existing']}")
    else:
        print(r)
    return 0 if r["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
