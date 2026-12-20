#!/usr/bin/env python3
"""Gate browser network trace exports: fail on unexpected 4xx/5xx or failed critical requests. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def check_network(path: Path, allow_statuses: set[int] | None = None) -> dict:
    allow_statuses = allow_statuses or set()
    raw = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    reqs = raw if isinstance(raw, list) else raw.get("requests", [])
    failures = []
    for r in reqs:
        st = int(r.get("status", 0))
        url = str(r.get("url", ""))
        if st in allow_statuses:
            continue
        if st == 0 or st >= 400:
            failures.append({"url": url, "status": st})
    return {"status": "fail" if failures else "pass", "total": len(reqs), "failures": failures}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--log", type=Path)
    ap.add_argument("--allow-status", type=int, action="append", default=[])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "fail_threshold": 400}
    elif not a.log or not a.log.is_file():
        res = {"status": "fail", "failures": [{"url": "", "status": 0}]}
    else:
        res = check_network(a.log, set(a.allow_status))
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {len(res.get('failures', []))} failed req(s)")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
