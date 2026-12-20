#!/usr/bin/env python3
"""Scan a repository for build manifests, CLI entrypoints and server files. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".next", ".pytest_cache"}
MANIFESTS = {"pyproject.toml", "package.json", "Cargo.toml", "go.mod", "Makefile", "Dockerfile", "docker-compose.yml"}
ENTRY_RX = re.compile(r'if\s+__name__\s*==\s*["\']__main__["\']|createServer\(|app\.listen\(|FastAPI\(|Flask\(|argparse\.ArgumentParser')


def scan(root: Path) -> dict:
    manifests, entrypoints = [], []
    for p in sorted(root.rglob("*")):
        if any(part in SKIP for part in p.relative_to(root).parts) or not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if p.name in MANIFESTS:
            manifests.append(rel)
        elif p.suffix in {".py", ".js", ".ts", ".mjs", ".cjs"} and p.stat().st_size < 300_000:
            txt = p.read_text(encoding="utf-8", errors="replace")
            if ENTRY_RX.search(txt):
                entrypoints.append(rel)
    return {"status": "pass", "root": str(root), "manifests": manifests, "entrypoints": entrypoints}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "manifests": len(MANIFESTS)}
    else:
        res = scan(a.root)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {len(res.get('entrypoints', []))} entrypoint(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
