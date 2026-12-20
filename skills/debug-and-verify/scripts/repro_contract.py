#!/usr/bin/env python3
"""Validate that a bug reproduction record names exact command, expected, and actual failure. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

REQUIRED = ("symptom", "command", "expected", "actual")


def check(path: Path) -> dict:
    if not path.is_file():
        return {"status": "fail", "issues": [f"file not found: {path}"]}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return {"status": "fail", "issues": [f"invalid JSON: {exc}"]}
    issues = [f"missing {k}" for k in REQUIRED if not str(data.get(k, "")).strip()]
    if data.get("expected") and data.get("expected") == data.get("actual"):
        issues.append("expected and actual are identical; not a failing reproduction")
    return {"status": "fail" if issues else "pass", "issues": issues}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "repro.json"
        p.write_text(json.dumps({"symptom": "500 on POST", "command": "pytest -k post", "expected": "201", "actual": "500"}), encoding="utf-8")
        ok = check(p)
        p.write_text(json.dumps({"symptom": "broken", "expected": "200", "actual": "200"}), encoding="utf-8")
        bad = check(p)
        return {"status": "ok" if ok["status"] == "pass" and bad["status"] == "fail" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else (check(args.file) if args.file else {"status": "fail", "issues": ["--file required"]})
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: issues={len(res.get('issues', []))}")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
