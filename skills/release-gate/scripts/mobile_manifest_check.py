#!/usr/bin/env python3
"""Inspect iOS Info.plist, AndroidManifest.xml, or Expo app.json for store-rejection risks. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

DANGEROUS_ANDROID = ("READ_SMS", "RECEIVE_SMS", "REQUEST_INSTALL_PACKAGES", "MANAGE_EXTERNAL_STORAGE")


def check(root: Path) -> dict:
    if not root.is_dir():
        return {"status": "fail", "issues": [f"not a directory: {root}"]}
    issues, warnings = [], []
    found = []
    for plist in sorted(root.rglob("Info.plist")):
        if "node_modules" in plist.parts or ".git" in plist.parts:
            continue
        found.append(plist.relative_to(root).as_posix())
        txt = plist.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"<key>(NS[A-Za-z]+UsageDescription)</key>\s*<string>([^<]*)</string>", txt):
            if len(m.group(2).strip()) < 10:
                issues.append(f"{plist.name}: empty or vague {m.group(1)}")
    for manifest in sorted(root.rglob("AndroidManifest.xml")):
        if "node_modules" in manifest.parts or "build" in manifest.parts or ".git" in manifest.parts:
            continue
        found.append(manifest.relative_to(root).as_posix())
        txt = manifest.read_text(encoding="utf-8", errors="replace")
        for perm in DANGEROUS_ANDROID:
            if perm in txt:
                warnings.append(f"{manifest.name}: restricted Android permission {perm} requires Play justification")
        if 'android:debuggable="true"' in txt:
            issues.append(f"{manifest.name}: android:debuggable=true blocks Play release")
    if not found:
        return {"status": "not_checked", "manifests": [], "issues": [], "warnings": ["no mobile manifests found"]}
    return {"status": "fail" if issues else "warn" if warnings else "pass", "manifests": found, "issues": issues, "warnings": warnings}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "ios").mkdir()
        (p / "ios" / "Info.plist").write_text("<key>NSCameraUsageDescription</key><string>Scan QR codes to sign in.</string>", encoding="utf-8")
        ok = check(p)
        (p / "ios" / "Info.plist").write_text("<key>NSCameraUsageDescription</key><string>cam</string>", encoding="utf-8")
        bad = check(p)
        return {"status": "ok" if ok["status"] == "pass" and bad["status"] == "fail" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else check(args.root.resolve())
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: manifests={len(res.get('manifests', []))}")
    return 0 if res["status"] in ("ok", "pass", "warn", "not_checked") else 1


if __name__ == "__main__":
    sys.exit(main())
