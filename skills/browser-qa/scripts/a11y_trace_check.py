#!/usr/bin/env python3
"""Check an accessibility trace summary for focus traps, unnamed controls and landmarks. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ZERO_GATES = ("focus_traps", "unnamed_controls", "missing_main_landmark")


def load_counts(path: Path) -> dict[str, int]:
    if path.suffix.lower() == ".json":
        return {k: int(v) for k, v in json.loads(path.read_text(encoding="utf-8")).items() if str(v).isdigit()}
    out: dict[str, int] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if ":" in line and "[" not in line.split(":", 1)[0]:
            k, v = line.split(":", 1)
            if v.strip().isdigit():
                out[k.strip()] = int(v.strip())
    return out


def check_trace(counts: dict[str, int]) -> dict:
    issues = [f"{k}={counts.get(k, 0)} (must be 0)" for k in ZERO_GATES if counts.get(k, 0) > 0]
    warns = [f"broken_heading_jumps={counts['broken_heading_jumps']}"] if counts.get("broken_heading_jumps", 0) > 0 else []
    status = "fail" if issues else ("warn" if warns else "pass")
    return {"status": status, "counts": counts, "issues": issues, "warnings": warns}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trace", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        ok = check_trace({"focus_traps": 0, "unnamed_controls": 0, "missing_main_landmark": 0})
        bad = check_trace({"focus_traps": 1, "unnamed_controls": 0, "missing_main_landmark": 0})
        res = {"status": "ok" if ok["status"] == "pass" and bad["status"] == "fail" else "fail"}
    elif not a.trace or not a.trace.is_file():
        res = {"status": "fail", "issues": ["trace file missing"]}
    else:
        res = check_trace(load_counts(a.trace))
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('issues', [])}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
