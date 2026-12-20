#!/usr/bin/env python3
"""Map security-relevant entrypoints, auth files, migrations, and configs. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".next", "dist", "build", "__pycache__", ".venv", "venv", ".pytest_cache"}
ROUTE_RE = re.compile(r"(route\.(?:ts|js)|(?:routes?|controllers?|handlers?|endpoints?)\.(?:ts|js|py|go)|views\.py)$", re.I)
AUTH_RE = re.compile(r"(auth|session|jwt|oauth|rbac|middleware|policy|rls|permission)", re.I)
MIG_RE = re.compile(r"migrations?/.*\.sql$", re.I)


def scan(root: Path) -> dict:
    if not root.is_dir():
        return {"status": "fail", "issues": [f"not a directory: {root}"]}
    routes, auth_files, migrations, configs = [], [], [], []
    total = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel_parts = p.relative_to(root).parts
        if set(rel_parts) & SKIP_DIRS:
            continue
        total += 1
        rel = p.relative_to(root).as_posix()
        if ROUTE_RE.search(rel):
            routes.append(rel)
        if AUTH_RE.search(rel):
            auth_files.append(rel)
        if MIG_RE.search(rel):
            migrations.append(rel)
        if p.name in {".env.example", "docker-compose.yml", "Dockerfile", "vercel.json", "next.config.ts", "next.config.mjs"}:
            configs.append(rel)
    return {
        "status": "ok",
        "files_scanned": total,
        "entrypoints": routes[:100],
        "auth_files": auth_files[:100],
        "migrations": migrations[:100],
        "configs": configs,
    }


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "src" / "app" / "api" / "users").mkdir(parents=True)
        (p / "src" / "app" / "api" / "users" / "route.ts").write_text("export async function GET(){}", encoding="utf-8")
        (p / "src" / "auth.ts").write_text("export const check = () => true;", encoding="utf-8")
        res = scan(p)
        ok = res["status"] == "ok" and len(res["entrypoints"]) == 1 and len(res["auth_files"]) == 1
        return {"status": "ok" if ok else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else scan(args.root.resolve())
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: entrypoints={len(res.get('entrypoints', []))}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
