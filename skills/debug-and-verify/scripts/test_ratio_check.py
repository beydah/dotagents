#!/usr/bin/env python3
"""Measure source-to-test file coverage ratio across a repository. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".next", "dist", "build", "__pycache__", ".venv", ".pytest_cache"}
CODE_EXTS = {".py", ".ts", ".tsx", ".js", ".mjs", ".go", ".rs"}
TEST_RE = re.compile(r"(^|/)tests?/|\.test\.|\.spec\.|test_.*\.py$", re.I)


def scan(root: Path) -> dict:
    if not root.is_dir():
        return {"status": "fail", "issues": [f"not a directory: {root}"]}
    src_n, test_n = 0, 0
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in CODE_EXTS:
            continue
        if set(p.relative_to(root).parts) & SKIP_DIRS:
            continue
        rel = p.relative_to(root).as_posix()
        if TEST_RE.search(rel):
            test_n += 1
        else:
            src_n += 1
    ratio = round(test_n / src_n, 2) if src_n else 1.0
    return {"status": "warn" if src_n > 0 and test_n == 0 else "pass", "source_files": src_n, "test_files": test_n, "ratio": ratio}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "src").mkdir()
        (p / "tests").mkdir()
        (p / "src" / "a.py").write_text("x=1", encoding="utf-8")
        warn = scan(p)
        (p / "tests" / "test_a.py").write_text("assert True", encoding="utf-8")
        ok = scan(p)
        return {"status": "ok" if warn["status"] == "warn" and ok["status"] == "pass" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else scan(args.root.resolve())
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: src={res.get('source_files', 0)} tests={res.get('test_files', 0)}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
