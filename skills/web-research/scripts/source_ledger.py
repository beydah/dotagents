#!/usr/bin/env python3
"""Score source authority tiers in a TOON source ledger. Read-only."""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

VALID_TIERS = {"T1", "T2", "T3", "T4"}


def analyze_ledger(path: Path) -> dict:
    counts = {t: 0 for t in sorted(VALID_TIERS)}
    issues: list[str] = []
    total = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.endswith(":") or ":" in s.split(",", 1)[0]:
            continue
        row = next(csv.reader(io.StringIO(s)), [])
        if len(row) < 4:
            continue
        sid, tier, _dt, url = row[0].strip(), row[1].strip().upper(), row[2].strip(), row[3].strip()
        if tier not in VALID_TIERS:
            issues.append(f"{sid}: invalid tier {tier!r}")
            continue
        counts[tier] += 1
        total += 1
        if not url.startswith(("https://", "http://")):
            issues.append(f"{sid}: non-URL reference {url!r}")
    if total == 0:
        issues.append("no sources recorded")
    elif counts["T1"] == 0 and counts["T2"] == 0:
        issues.append("zero T1/T2 authoritative sources; only T3/T4 present")
    return {"status": "fail" if issues else "pass", "total": total, "tiers": counts, "issues": issues}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ledger", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "tiers": sorted(VALID_TIERS)}
    elif not a.ledger or not a.ledger.is_file():
        res = {"status": "fail", "issues": ["ledger file missing"]}
    else:
        res = analyze_ledger(a.ledger)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('total', 0)} source(s)")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
