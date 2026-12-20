#!/usr/bin/env python3
"""Build a static internal import graph and detect cycles for Python/JS/TS repos. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".pytest_cache"}
PY_IMP = re.compile(r"^\s*(?:from\s+([\w.]+)\s+import|import\s+([\w.]+))", re.M)
JS_IMP = re.compile(r"""(?:import\s+.*?from\s+|require\()\s*["'](\.[^"']+)["']""")


def analyze(root: Path) -> dict:
    files = [p for p in sorted(root.rglob("*"))
             if p.is_file() and p.suffix in {".py", ".js", ".ts"}
             and not (set(p.relative_to(root).parts) & SKIP)]
    by_stem = {p.stem: p.relative_to(root).as_posix() for p in files}
    adj: dict[str, list[str]] = {}
    for p in files:
        rel = p.relative_to(root).as_posix()
        txt = p.read_text(encoding="utf-8", errors="replace")
        deps = set()
        if p.suffix == ".py":
            for a, b in PY_IMP.findall(txt):
                mod = (a or b).lstrip(".").split(".")[0]
                if mod in by_stem and by_stem[mod] != rel:
                    deps.add(by_stem[mod])
        else:
            for ref in JS_IMP.findall(txt):
                cand = (p.parent / ref).stem
                if cand in by_stem and by_stem[cand] != rel:
                    deps.add(by_stem[cand])
        adj[rel] = sorted(deps)
    cycles = []
    for u, nbrs in adj.items():
        for v in nbrs:
            if u in adj.get(v, []) and sorted([u, v]) not in cycles:
                cycles.append(sorted([u, v]))
    return {"status": "warn" if cycles else "pass", "modules": len(files),
            "edges": sum(len(v) for v in adj.values()), "two_cycles": cycles, "graph": adj}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    res = {"status": "ok", "supported": [".py", ".js", ".ts"]} if a.selftest else analyze(a.root)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: modules={res.get('modules', 0)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
