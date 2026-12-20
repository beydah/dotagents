#!/usr/bin/env python3
"""Ensure review verdict matches blocking finding counts (no approve with blocking issues). Read-only."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

VERDICTS = {"approve", "request-changes", "comment"}


def check(path: Path) -> dict:
    if not path.is_file():
        return {"status": "fail", "issues": [f"file not found: {path}"]}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return {"status": "fail", "issues": [f"invalid JSON: {exc}"]}
    issues = []
    verdict = data.get("verdict")
    blocking = data.get("blocking_count", 0)
    if verdict not in VERDICTS:
        issues.append(f"invalid verdict: {verdict!r}")
    if verdict == "approve" and blocking > 0:
        issues.append("cannot approve while blocking_count > 0")
    if not str(data.get("summary", "")).strip():
        issues.append("summary missing")
    return {"status": "fail" if issues else "pass", "verdict": verdict, "issues": issues}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "rep.json"
        p.write_text(json.dumps({"verdict": "approve", "blocking_count": 0, "summary": "Clean diff."}), encoding="utf-8")
        ok = check(p)
        p.write_text(json.dumps({"verdict": "approve", "blocking_count": 2, "summary": "Looks ok"}), encoding="utf-8")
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
