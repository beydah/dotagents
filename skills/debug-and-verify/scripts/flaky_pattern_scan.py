#!/usr/bin/env python3
"""Scan test files for flaky patterns (hard sleeps, skipped assertions, wall-clock races). Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", ".pytest_cache"}
FLAKY = [
    ("sleep_call", re.compile(r"\b(?:time\.sleep|setTimeout|waitForTimeout)\s*\(")),
    ("unconditional_skip", re.compile(r"\b(?:test\.skip|it\.skip|xit|pytest\.mark\.skip\s*\(\s*\))")),
    ("bare_except_pass", re.compile(r"except\s*:\s*pass")),
]


def scan(root: Path) -> dict:
    if not root.is_dir():
        return {"status": "fail", "issues": [f"not a directory: {root}"]}
    hits = []
    scanned = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in {".py", ".ts", ".tsx", ".js"}:
            continue
        if set(p.relative_to(root).parts) & SKIP_DIRS:
            continue
        rel = p.relative_to(root).as_posix()
        if "test" not in rel.lower() and "spec" not in rel.lower():
            continue
        scanned += 1
        for lineno, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for kind, rx in FLAKY:
                if rx.search(line):
                    hits.append({"kind": kind, "file": rel, "line": lineno})
    return {"status": "warn" if hits else "pass", "test_files_scanned": scanned, "hits": hits[:100]}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "test_ok.py").write_text("def test_a(): assert 1 == 1\n", encoding="utf-8")
        ok = scan(p)
        (p / "test_flaky.py").write_text("import time\ndef test_b(): time.sleep(2)\n", encoding="utf-8")
        warn = scan(p)
        return {"status": "ok" if ok["status"] == "pass" and warn["status"] == "warn" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else scan(args.root.resolve())
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: hits={len(res.get('hits', []))}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
