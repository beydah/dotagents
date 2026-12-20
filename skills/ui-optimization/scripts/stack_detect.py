#!/usr/bin/env python3
"""Detect a frontend project's stack for ui-optimization library selection.

Reads package.json, components.json, tailwind config / CSS imports, tsconfig and native
markers under --root. Prints the stack and a `gate` (react-tailwind, react, vue-svelte,
html, native) that library_select.py takes. --write saves outputs/stack.toon.
Status: ok | error.
"""
import argparse, json, sys, tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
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


def selftest():
    with tempfile.TemporaryDirectory() as t:
        Path(t, "package.json").write_text(json.dumps({"dependencies": {"react": "19", "sonner": "2"},
                                                        "devDependencies": {"tailwindcss": "4"}}), encoding="utf-8")
        r = detect(t)
        assert r["gate"] == "react-tailwind" and "sonner" in r["installed"], r
        Path(t, "package.json").write_text("{", encoding="utf-8")
        assert detect(t)["status"] == "error"
    with tempfile.TemporaryDirectory() as t:
        assert detect(t)["gate"] == "html"
    return {"status": "ok", "selftest": "passed"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--write", action="store_true", help="save outputs/stack.toon")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    r = selftest() if a.selftest else detect(a.root)
    if a.write and r["status"] == "ok" and not a.selftest:
        out = SKILL / "outputs" / "stack.toon"
        toon().dump(r, out)
        r["written"] = str(out)
    print(json.dumps(r, ensure_ascii=False) if a.json else "\n".join(f"{k}: {v}" for k, v in r.items()))
    return 0 if r["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
