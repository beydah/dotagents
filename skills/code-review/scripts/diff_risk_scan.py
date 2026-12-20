#!/usr/bin/env python3
"""Assess git diff size, high-risk file touches, and test pairing. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HIGH_RISK_RE = re.compile(r"(auth|security|migration|schema|payment|billing|middleware|\.github/workflows|package\.json)", re.I)
TEST_RE = re.compile(r"(^|/)tests?/|\.test\.|\.spec\.|test_.*\.py$", re.I)


def analyze_paths(paths: list[str]) -> dict:
    high_risk = [p for p in paths if HIGH_RISK_RE.search(p)]
    test_files = [p for p in paths if TEST_RE.search(p)]
    code_files = [p for p in paths if not TEST_RE.search(p) and Path(p).suffix in {".py", ".ts", ".tsx", ".js", ".go", ".rs", ".php"}]
    warnings = []
    if code_files and not test_files:
        warnings.append("code files changed with no test files in diff")
    if len(paths) > 30:
        warnings.append(f"large diff ({len(paths)} files); consider splitting")
    return {
        "status": "warn" if warnings or high_risk else "pass",
        "changed_files": len(paths),
        "high_risk_files": high_risk,
        "test_files": len(test_files),
        "warnings": warnings,
    }


def scan(root: Path, base: str | None = None) -> dict:
    cmd = ["git", "-C", str(root), "diff", "--name-only"] + ([f"{base}...HEAD"] if base else ["HEAD"])
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        return {"status": "warn", "changed_files": 0, "high_risk_files": [], "test_files": 0, "warnings": ["git diff unavailable"]}
    paths = [l.strip() for l in r.stdout.splitlines() if l.strip()]
    return analyze_paths(paths)


def selftest() -> dict:
    ok = analyze_paths(["src/util.py", "tests/test_util.py"])
    warn = analyze_paths(["src/auth/login.ts"])
    return {"status": "ok" if ok["status"] == "pass" and warn["status"] == "warn" and warn["high_risk_files"] else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--base", default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else scan(args.root.resolve(), args.base)
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: changed={res.get('changed_files', 0)}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
