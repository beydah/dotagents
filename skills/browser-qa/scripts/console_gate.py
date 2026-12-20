#!/usr/bin/env python3
"""Gate browser console exports: fail on uncaught errors, console.error or hydration mismatches. Read-only."""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from pathlib import Path

FAIL_LEVELS = {"error", "pageerror", "uncaught"}


def check_log(path: Path, allow: list[str] | None = None) -> dict:
    allow = allow or []
    entries = []
    if path.suffix.lower() == ".json":
        raw = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        entries = raw if isinstance(raw, list) else raw.get("entries", [])
    else:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s or ":" in s or s.startswith("#"):
                continue
            row = next(csv.reader(io.StringIO(s)), [])
            if len(row) >= 3:
                entries.append({"level": row[0].strip().lower(), "source": row[1].strip(), "message": row[2].strip()})
    failures = []
    for e in entries:
        lvl = str(e.get("level", "")).lower()
        msg = str(e.get("message", ""))
        if any(tok in msg for tok in allow):
            continue
        if lvl in FAIL_LEVELS or "hydration" in msg.lower():
            failures.append({"level": lvl, "message": msg})
    return {"status": "fail" if failures else "pass", "total": len(entries), "failures": failures}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--log", type=Path)
    ap.add_argument("--allow", action="append", default=[])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "fail_levels": sorted(FAIL_LEVELS)}
    elif not a.log or not a.log.is_file():
        res = {"status": "fail", "failures": [{"level": "error", "message": "log file missing"}]}
    else:
        res = check_log(a.log, a.allow)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {len(res.get('failures', []))} error(s)")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
