#!/usr/bin/env python3
"""Evaluate a TOON parity matrix and fail if any P0 capability is unverified or divergent. Read-only."""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

PASS_STATES = {"verified", "equivalent"}


def check_matrix(matrix: Path) -> dict:
    total = passed = 0
    blockers: list[str] = []
    for line in matrix.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or ":" in s or s.startswith("#"):
            continue
        row = next(csv.reader(io.StringIO(s)), [])
        if len(row) < 4:
            continue
        pid, cap, prio, st = row[0].strip(), row[1].strip(), row[2].strip().upper(), row[3].strip().lower()
        total += 1
        if st in PASS_STATES:
            passed += 1
        elif prio == "P0" or st == "divergent":
            blockers.append(f"{pid} ({prio}/{st}): {cap}")
    pct = round((passed / total) * 100, 1) if total else 0.0
    status = "fail" if blockers else ("pass" if total and passed == total else "warn")
    return {"status": status, "total": total, "passed": passed, "parity_pct": pct, "blockers": blockers}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--matrix", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "pass_states": sorted(PASS_STATES)}
    elif not a.matrix or not a.matrix.is_file():
        res = {"status": "fail", "blockers": ["matrix file missing"]}
    else:
        res = check_matrix(a.matrix)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('parity_pct', 0)}%")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
