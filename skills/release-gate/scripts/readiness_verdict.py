#!/usr/bin/env python3
"""Validate a release readiness report JSON: CLEAR cannot coexist with critical_blockers. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path


def check(path: Path) -> dict:
    if not path.is_file():
        return {"status": "fail", "issues": [f"file not found: {path}"]}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return {"status": "fail", "issues": [f"invalid JSON: {exc}"]}
    issues = []
    verdict = data.get("verdict")
    blockers = data.get("critical_blockers") or []
    if verdict not in ("CLEAR", "BLOCKED", "NOT_CHECKED"):
        issues.append(f"invalid verdict: {verdict!r}")
    if verdict == "CLEAR" and blockers:
        issues.append("verdict cannot be CLEAR while critical_blockers is non-empty")
    if verdict == "BLOCKED" and not blockers:
        issues.append("verdict is BLOCKED but critical_blockers is empty")
    return {"status": "fail" if issues else "pass", "verdict": verdict, "issues": issues}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "r.json"
        p.write_text(json.dumps({"verdict": "CLEAR", "critical_blockers": []}), encoding="utf-8")
        ok = check(p)
        p.write_text(json.dumps({"verdict": "CLEAR", "critical_blockers": ["debuggable=true"]}), encoding="utf-8")
        bad = check(p)
        return {"status": "ok" if ok["status"] == "pass" and bad["status"] == "fail" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else (check(args.file) if args.file else {"status": "fail", "issues": ["--file required"]})
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: verdict={res.get('verdict')}")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
