#!/usr/bin/env python3
"""Check a security audit report JSON for completeness, limitations, and count accuracy. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

REQUIRED = ("date", "repo", "mode", "summary", "counts", "limitations")


def check_report(path: Path) -> dict:
    if not path.is_file():
        return {"status": "fail", "issues": [f"file not found: {path}"]}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return {"status": "fail", "issues": [f"invalid JSON: {exc}"]}
    issues = []
    for k in REQUIRED:
        if k not in data or data[k] in ("", None):
            issues.append(f"missing required field: {k}")
    lims = data.get("limitations")
    if not isinstance(lims, list) or not lims:
        issues.append("limitations must list at least one explicit audit boundary")
    counts = data.get("counts")
    if isinstance(counts, dict):
        for st in ("confirmed", "needs_validation", "rejected"):
            if not isinstance(counts.get(st), int) or counts[st] < 0:
                issues.append(f"counts.{st} must be a non-negative integer")
    else:
        issues.append("counts must be an object")
    return {"status": "fail" if issues else "pass", "issues": issues}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "report.json"
        p.write_text(json.dumps({
            "date": "2026-12-20", "repo": "demo", "mode": "diff-review",
            "summary": "No confirmed issues.", "counts": {"confirmed": 0, "needs_validation": 0, "rejected": 1},
            "limitations": ["Static source review only; runtime config not inspected."],
        }), encoding="utf-8")
        ok = check_report(p)
        p.write_text(json.dumps({"repo": "demo"}), encoding="utf-8")
        bad = check_report(p)
        return {"status": "ok" if ok["status"] == "pass" and bad["status"] == "fail" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        res = selftest()
    elif args.file:
        res = check_report(args.file)
    else:
        res = {"status": "fail", "issues": ["--file or --selftest required"]}
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: issues={len(res.get('issues', []))}")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
