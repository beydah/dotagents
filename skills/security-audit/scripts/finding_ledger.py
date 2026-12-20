#!/usr/bin/env python3
"""Validate a JSON findings ledger against security-audit schema and disproof rules. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

VALID_SEV = {"critical", "high", "medium", "low", "info"}
VALID_STATUS = {"confirmed", "needs_validation", "rejected"}
REQUIRED_FIELDS = ("id", "title", "severity", "status", "location", "evidence", "disproof_check", "minimal_fix")


def validate(path: Path) -> dict:
    if not path.is_file():
        return {"status": "fail", "issues": [f"file not found: {path}"]}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return {"status": "fail", "issues": [f"invalid JSON: {exc}"]}
    items = data.get("findings") if isinstance(data, dict) else data
    if not isinstance(items, list):
        return {"status": "fail", "issues": ["findings must be a list"]}

    issues = []
    seen_ids: set[str] = set()
    counts = {s: 0 for s in VALID_STATUS}
    for idx, f in enumerate(items, 1):
        if not isinstance(f, dict):
            issues.append(f"entry {idx} is not an object")
            continue
        for req in REQUIRED_FIELDS:
            if not str(f.get(req, "")).strip():
                issues.append(f"entry {idx} ({f.get('id', '?')}): missing {req}")
        fid = str(f.get("id", ""))
        if fid in seen_ids:
            issues.append(f"duplicate finding id: {fid}")
        seen_ids.add(fid)
        if f.get("severity") not in VALID_SEV:
            issues.append(f"{fid}: invalid severity {f.get('severity')!r}")
        st = f.get("status")
        if st not in VALID_STATUS:
            issues.append(f"{fid}: invalid status {st!r}")
        else:
            counts[st] += 1
    return {"status": "fail" if issues else "pass", "total": len(items), "counts": counts, "issues": issues}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "findings.json"
        good = {"findings": [{
            "id": "F01", "title": "IDOR on export", "severity": "high", "status": "confirmed",
            "location": "src/api/export.ts:42", "evidence": "req.params.id queried without tenant_id",
            "disproof_check": "verified no middleware or RLS filter", "minimal_fix": "scope query to session.tenantId",
        }]}
        p.write_text(json.dumps(good), encoding="utf-8")
        ok = validate(p)
        p.write_text(json.dumps({"findings": [{"id": "F01", "status": "maybe"}]}), encoding="utf-8")
        bad = validate(p)
        return {"status": "ok" if ok["status"] == "pass" and bad["status"] == "fail" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        res = selftest()
    elif args.file:
        res = validate(args.file)
    else:
        res = {"status": "fail", "issues": ["--file or --selftest required"]}
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: issues={len(res.get('issues', []))}")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
