#!/usr/bin/env python3
"""Inventory HTTP routes and environment variable references in source files. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".pytest_cache"}
ROUTE_RX = re.compile(r"""@(?:app|router)\.(get|post|put|patch|delete|route)\(\s*["']([^"']+)["']""", re.I)
JS_ROUTE_RX = re.compile(r"""(?:app|router)\.(get|post|put|patch|delete)\(\s*["']([^"']+)["']""", re.I)
ENV_RX = re.compile(r"""(?:os\.environ\.get\(|os\.getenv\(|process\.env\.)["']?([A-Z][A-Z0-9_]{2,})""")


def scan_surface(root: Path) -> dict:
    routes, env_vars = [], set()
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix not in {".py", ".js", ".ts", ".tsx"}:
            continue
        if set(p.relative_to(root).parts) & SKIP or p.stat().st_size > 400_000:
            continue
        rel = p.relative_to(root).as_posix()
        for ln, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for rx in (ROUTE_RX, JS_ROUTE_RX):
                for m in rx.finditer(line):
                    routes.append({"method": m.group(1).upper(), "path": m.group(2), "file": rel, "line": ln})
            for m in ENV_RX.finditer(line):
                env_vars.add(m.group(1))
    return {"status": "pass", "routes": routes, "env_vars": sorted(env_vars)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        m = ROUTE_RX.search('@app.get("/health")')
        e = ENV_RX.search('os.getenv("DATABASE_URL")')
        res = {"status": "ok" if m and e else "fail"}
    else:
        res = scan_surface(a.root)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {len(res.get('routes', []))} route(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
