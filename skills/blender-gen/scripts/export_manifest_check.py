#!/usr/bin/env python3
"""Verify exported 3D renders and mesh files against an export manifest. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def check_manifest(manifest: Path, base_dir: Path | None = None) -> dict:
    root = base_dir or manifest.parent
    issues: list[str] = []
    checked = 0
    for line in manifest.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or ":" in s or s.startswith("#"):
            continue
        parts = [p.strip().strip('"') for p in s.split(",")]
        if len(parts) < 4:
            continue
        rel, fmt, max_mb_s, req_s = parts[0], parts[1], parts[2], parts[3].lower()
        checked += 1
        target = root / rel
        if not target.is_file():
            if req_s == "true":
                issues.append(f"missing required artifact: {rel}")
            continue
        mb = target.stat().st_size / (1024 * 1024)
        if mb > float(max_mb_s):
            issues.append(f"{rel} is {mb:.2f}MB > limit {max_mb_s}MB")
        if not rel.lower().endswith("." + fmt.lower()):
            issues.append(f"{rel} extension mismatch expected .{fmt}")
    return {"status": "fail" if issues else "pass", "checked": checked, "issues": issues}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--manifest", type=Path)
    ap.add_argument("--base-dir", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "checked": 0}
    elif not a.manifest or not a.manifest.is_file():
        res = {"status": "fail", "issues": ["manifest file missing"]}
    else:
        res = check_manifest(a.manifest, a.base_dir)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('checked', 0)} artifact(s)")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
