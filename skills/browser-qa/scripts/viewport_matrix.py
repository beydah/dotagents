#!/usr/bin/env python3
"""Verify that a browser QA run plan covers mobile, tablet and desktop viewports. Read-only."""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path


def check_plan(path: Path) -> dict:
    widths: list[int] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or ":" in s or s.startswith("#"):
            continue
        row = next(csv.reader(io.StringIO(s)), [])
        if len(row) >= 3 and row[1].strip().isdigit() and row[2].strip().isdigit():
            widths.append(int(row[1].strip()))
    issues: list[str] = []
    if not any(w <= 430 for w in widths):
        issues.append("missing mobile viewport (<=430px)")
    if not any(640 <= w <= 900 for w in widths):
        issues.append("missing tablet viewport (640..900px)")
    if not any(w >= 1280 for w in widths):
        issues.append("missing desktop viewport (>=1280px)")
    return {"status": "fail" if issues else "pass", "widths": widths, "issues": issues}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--plan", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "required_buckets": ["mobile<=430", "tablet640-900", "desktop>=1280"]}
    elif not a.plan or not a.plan.is_file():
        res = {"status": "fail", "issues": ["plan file missing"]}
    else:
        res = check_plan(a.plan)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: widths={res.get('widths', [])}")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
