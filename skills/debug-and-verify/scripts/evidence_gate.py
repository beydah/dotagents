#!/usr/bin/env python3
"""Enforce verification-before-completion evidence (command + exit_code == 0 + no hedging). Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

HEDGE_RE = re.compile(r"\b(should work|probably passes|looks good|likely fixed|untested)\b", re.I)


def check(path: Path) -> dict:
    if not path.is_file():
        return {"status": "fail", "issues": [f"file not found: {path}"]}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return {"status": "fail", "issues": [f"invalid JSON: {exc}"]}
    issues = []
    if not str(data.get("command", "")).strip():
        issues.append("missing executed verification command")
    if data.get("exit_code") != 0:
        issues.append(f"exit_code must be 0, got {data.get('exit_code')!r}")
    summary = str(data.get("summary", ""))
    if not summary.strip():
        issues.append("missing raw output summary")
    elif HEDGE_RE.search(summary):
        issues.append("summary uses speculative hedging instead of measured output")
    return {"status": "fail" if issues else "pass", "issues": issues}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "ev.json"
        p.write_text(json.dumps({"command": "pytest -q", "exit_code": 0, "summary": "42 passed in 1.2s"}), encoding="utf-8")
        ok = check(p)
        p.write_text(json.dumps({"command": "pytest -q", "exit_code": 0, "summary": "should work now"}), encoding="utf-8")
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
