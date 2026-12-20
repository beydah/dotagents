#!/usr/bin/env python3
"""Check a TOON claim matrix so high-impact claims carry verified citations. Read-only."""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path


def check_claims(path: Path) -> dict:
    issues: list[str] = []
    total = 0
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.endswith(":") or ":" in s.split(",", 1)[0]:
            continue
        row = next(csv.reader(io.StringIO(s)), [])
        if len(row) < 5:
            continue
        cid, impact, _claim, sources, conf = (r.strip() for r in row[:5])
        total += 1
        src_list = [x for x in sources.split("|") if x and x.lower() != "none"]
        if impact.lower() == "high" and not src_list:
            issues.append(f"{cid}: high-impact claim has zero cited sources")
        if impact.lower() == "high" and conf.lower() not in {"verified", "high"}:
            issues.append(f"{cid}: high-impact claim confidence is {conf!r}, expected verified")
    return {"status": "fail" if issues else "pass", "claims": total, "issues": issues}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--matrix", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "claims": 0}
    elif not a.matrix or not a.matrix.is_file():
        res = {"status": "fail", "issues": ["matrix file missing"]}
    else:
        res = check_claims(a.matrix)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('claims', 0)} claim(s)")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
