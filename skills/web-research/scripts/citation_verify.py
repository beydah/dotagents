#!/usr/bin/env python3
"""Verify that inline citation tags [S1] resolve to a source ledger and URLs are clean HTTPS. Read-only."""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path

CITE_RX = re.compile(r"\[(S\d+)\]")


def verify(doc: Path, ledger: Path | None) -> dict:
    text = doc.read_text(encoding="utf-8", errors="replace")
    cited = sorted(set(CITE_RX.findall(text)))
    issues: list[str] = []
    defined: dict[str, str] = {}
    if ledger and ledger.is_file():
        for line in ledger.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or s.endswith(":") or ":" in s.split(",", 1)[0]:
                continue
            row = next(csv.reader(io.StringIO(s)), [])
            if len(row) >= 4:
                defined[row[0].strip()] = row[3].strip()
        for cid in cited:
            if cid not in defined:
                issues.append(f"dangling citation [{cid}] not in ledger")
        for sid, url in defined.items():
            if not url.startswith("https://"):
                issues.append(f"{sid}: expected https:// URL, got {url!r}")
    elif not cited:
        issues.append("document contains zero [S#] citations")
    return {"status": "fail" if issues else "pass", "cited": cited, "defined": len(defined), "issues": issues}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--doc", type=Path)
    ap.add_argument("--ledger", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        found = CITE_RX.findall("Confirmed by [S1] and [S2].")
        res = {"status": "ok" if found == ["S1", "S2"] else "fail", "found": found}
    elif not a.doc or not a.doc.is_file():
        res = {"status": "fail", "issues": ["doc file missing"]}
    else:
        res = verify(a.doc, a.ledger)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {len(res.get('cited', []))} citation(s)")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
