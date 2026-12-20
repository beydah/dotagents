#!/usr/bin/env python3
"""Flag oversized Markdown/TOON instruction files in a workspace that inflate agent context. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "outputs", "dist", "build", "__pycache__", ".pytest_cache"}


def scan(root: Path, max_kb: int = 24) -> dict:
    if not root.is_dir():
        return {"status": "fail", "issues": [f"not a directory: {root}"]}
    heavy = []
    scanned = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in {".md", ".toon"}:
            continue
        if set(p.relative_to(root).parts) & SKIP_DIRS:
            continue
        scanned += 1
        kb = round(p.stat().st_size / 1024, 1)
        if kb > max_kb:
            heavy.append({"file": p.relative_to(root).as_posix(), "kb": kb})
    return {"status": "warn" if heavy else "pass", "files_scanned": scanned, "heavy_files": heavy[:50]}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "small.md").write_text("# hi\n", encoding="utf-8")
        ok = scan(p, max_kb=1)
        (p / "huge.md").write_text("x" * 2048, encoding="utf-8")
        warn = scan(p, max_kb=1)
        return {"status": "ok" if ok["status"] == "pass" and warn["status"] == "warn" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--max-kb", type=int, default=24)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else scan(args.root.resolve(), args.max_kb)
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: heavy={len(res.get('heavy_files', []))}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
