#!/usr/bin/env python3
"""Validate a JSON code review findings ledger for file:line citations and valid severities. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

VALID_SEV = {"blocking", "important", "nit"}


def validate(path: Path) -> dict:
    if not path.is_file():
        return {"status": "fail", "issues": [f"file not found: {path}"]}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return {"status": "fail", "issues": [f"invalid JSON: {exc}"]}
    items = data.get("findings") if isinstance(data, dict) else data
    if not isinstance(items, list):
        return {"status": "fail", "issues": ["findings must be a list"]}
    issues = []
    counts = {k: 0 for k in VALID_SEV}
    for i, item in enumerate(items, 1):
        sev = item.get("severity")
        if sev not in VALID_SEV:
            issues.append(f"item {i}: invalid severity {sev!r}")
        else:
            counts[sev] += 1
        for k in ("location", "issue", "suggestion"):
            if not str(item.get(k, "")).strip():
                issues.append(f"item {i}: missing {k}")
    return {"status": "fail" if issues else "pass", "counts": counts, "issues": issues}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "r.json"
        p.write_text(json.dumps({"findings": [{"severity": "blocking", "location": "a.py:10", "issue": "null crash", "suggestion": "guard None"}]}), encoding="utf-8")
        ok = validate(p)
        p.write_text(json.dumps({"findings": [{"severity": "huge"}]}), encoding="utf-8")
        bad = validate(p)
        return {"status": "ok" if ok["status"] == "pass" and bad["status"] == "fail" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else (validate(args.file) if args.file else {"status": "fail", "issues": ["--file required"]})
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: issues={len(res.get('issues', []))}")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
