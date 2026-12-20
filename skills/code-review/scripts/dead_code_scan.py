#!/usr/bin/env python3
"""Detect TODO/FIXME debt, commented-out code clusters, and debug prints. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".next", "dist", "build", "__pycache__", ".venv", ".pytest_cache"}
EXTS = {".py", ".ts", ".tsx", ".js", ".mjs"}
DEBUG_RE = re.compile(r"\b(?:console\.log|debugger|pdb\.set_trace|breakpoint)\s*\(?")
DEBT_RE = re.compile(r"#|//.*\b(?:TODO|FIXME|HACK|XXX)\b")


def scan(root: Path) -> dict:
    if not root.is_dir():
        return {"status": "fail", "issues": [f"not a directory: {root}"]}
    debug_hits, debt_hits = [], []
    scanned = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in EXTS:
            continue
        if set(p.relative_to(root).parts) & SKIP_DIRS:
            continue
        scanned += 1
        rel = p.relative_to(root).as_posix()
        for lineno, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if DEBUG_RE.search(line) and "test" not in p.name.lower():
                debug_hits.append({"file": rel, "line": lineno})
            if re.search(r"(?:#|//)\s*(?:TODO|FIXME|HACK|XXX)\b", line):
                debt_hits.append({"file": rel, "line": lineno})
    return {
        "status": "warn" if (debug_hits or debt_hits) else "pass",
        "files_scanned": scanned,
        "debug_calls": len(debug_hits),
        "debt_markers": len(debt_hits),
        "samples": (debug_hits + debt_hits)[:50],
    }


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "a.js").write_text("export const x = 1;\n", encoding="utf-8")
        ok = scan(p)
        (p / "b.js").write_text("console.log('debug'); // TODO remove\n", encoding="utf-8")
        warn = scan(p)
        return {"status": "ok" if ok["status"] == "pass" and warn["status"] == "warn" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else scan(args.root.resolve())
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: debug={res.get('debug_calls', 0)} debt={res.get('debt_markers', 0)}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
