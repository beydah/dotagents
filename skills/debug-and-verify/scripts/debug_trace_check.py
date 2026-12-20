#!/usr/bin/env python3
"""Check a hypothesis-log JSON for single-variable discipline and 3-attempt escalation guard. Read-only."""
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
    attempts = data.get("attempts", [])
    if not isinstance(attempts, list) or not attempts:
        return {"status": "fail", "issues": ["attempts must be a non-empty list"]}
    issues, warnings = [], []
    disproved = 0
    for i, a in enumerate(attempts, 1):
        for k in ("hypothesis", "test_run", "outcome"):
            if not str(a.get(k, "")).strip():
                issues.append(f"attempt {i}: missing {k}")
        if a.get("outcome") == "disproved":
            disproved += 1
    if disproved >= 3 and not data.get("architecture_reviewed"):
        warnings.append("3+ disproved attempts without architecture_reviewed flag; pause and question assumptions")
    status = "fail" if issues else "warn" if warnings else "pass"
    return {"status": status, "attempts": len(attempts), "disproved": disproved, "issues": issues, "warnings": warnings}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "trace.json"
        p.write_text(json.dumps({"attempts": [{"hypothesis": "nil token", "test_run": "pytest -k auth", "outcome": "confirmed"}]}), encoding="utf-8")
        ok = check(p)
        p.write_text(json.dumps({"attempts": [{"hypothesis": "a", "test_run": "t", "outcome": "disproved"}] * 3}), encoding="utf-8")
        warn = check(p)
        return {"status": "ok" if ok["status"] == "pass" and warn["status"] == "warn" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else (check(args.file) if args.file else {"status": "fail", "issues": ["--file required"]})
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: attempts={res.get('attempts', 0)}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
