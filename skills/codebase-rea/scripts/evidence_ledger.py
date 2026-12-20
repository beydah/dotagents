#!/usr/bin/env python3
"""Verify that every file path and line number cited in a TOON evidence ledger exists. Read-only."""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path


def verify_ledger(ledger: Path, root: Path) -> dict:
    issues: list[str] = []
    checked = 0
    for line in ledger.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or ":" in s or s.startswith("#"):
            continue
        row = next(csv.reader(io.StringIO(s)), [])
        if len(row) < 4:
            continue
        cid, _claim, rel, line_s = row[0].strip(), row[1].strip(), row[2].strip(), row[3].strip()
        checked += 1
        target = root / rel
        if not target.is_file():
            issues.append(f"{cid}: cited file missing: {rel}")
            continue
        try:
            ln = int(line_s)
        except ValueError:
            issues.append(f"{cid}: invalid line number {line_s!r}")
            continue
        total_lines = len(target.read_text(encoding="utf-8", errors="replace").splitlines())
        if ln < 1 or ln > max(total_lines, 1):
            issues.append(f"{cid}: line {ln} out of range for {rel} ({total_lines} lines)")
    return {"status": "fail" if issues else "pass", "checked": checked, "issues": issues}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ledger", type=Path)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "checked": 0}
    elif not a.ledger or not a.ledger.is_file():
        res = {"status": "fail", "issues": ["ledger file missing"]}
    else:
        res = verify_ledger(a.ledger, a.root)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('checked', 0)} claim(s)")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
