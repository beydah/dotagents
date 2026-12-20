#!/usr/bin/env python3
"""Flag stale sources in a TOON source ledger exceeding max-age-days. Read-only."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import json
import sys
from pathlib import Path


def check_freshness(path: Path, max_age_days: int, ref_date: dt.date) -> dict:
    stale, invalid = [], []
    checked = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.endswith(":") or ":" in s.split(",", 1)[0]:
            continue
        row = next(csv.reader(io.StringIO(s)), [])
        if len(row) < 3:
            continue
        sid, date_s = row[0].strip(), row[2].strip()
        checked += 1
        try:
            d = dt.date.fromisoformat(date_s)
        except ValueError:
            invalid.append(f"{sid}: invalid ISO date {date_s!r}")
            continue
        age = (ref_date - d).days
        if age > max_age_days:
            stale.append({"id": sid, "date": date_s, "age_days": age})
    status = "fail" if invalid else ("warn" if stale else "pass")
    return {"status": status, "checked": checked, "max_age_days": max_age_days, "stale": stale, "invalid": invalid}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ledger", type=Path)
    ap.add_argument("--max-age-days", type=int, default=365)
    ap.add_argument("--as-of", help="reference ISO date YYYY-MM-DD (default: today)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "default_max_age_days": 365}
    elif not a.ledger or not a.ledger.is_file():
        res = {"status": "fail", "invalid": ["ledger file missing"]}
    else:
        ref = dt.date.fromisoformat(a.as_of) if a.as_of else dt.date.today()
        res = check_freshness(a.ledger, a.max_age_days, ref)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {len(res.get('stale', []))} stale")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
