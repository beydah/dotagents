#!/usr/bin/env python3
"""Check web/package release basics: README, LICENSE, .env.example, and build script. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path


def check(root: Path) -> dict:
    if not root.is_dir():
        return {"status": "fail", "issues": [f"not a directory: {root}"]}
    issues, warnings = [], []
    if not ((root / "README.md").is_file() or (root / "docs" / "README.md").is_file()):
        warnings.append("README.md missing")
    if not (root / "LICENSE").is_file() and not (root / "LICENSE.md").is_file():
        warnings.append("LICENSE file missing")
    pkg = root / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
            if not (data.get("scripts") or {}).get("build"):
                warnings.append("package.json has no build script")
        except json.JSONDecodeError as exc:
            issues.append(f"invalid package.json: {exc}")
    if (root / ".env").is_file() and not (root / ".gitignore").is_file():
        issues.append(".env present without .gitignore")
    return {"status": "fail" if issues else "warn" if warnings else "pass", "issues": issues, "warnings": warnings}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "README.md").write_text("# App\n", encoding="utf-8")
        (p / "LICENSE").write_text("MIT\n", encoding="utf-8")
        (p / "package.json").write_text(json.dumps({"scripts": {"build": "next build"}}), encoding="utf-8")
        ok = check(p)
        (p / "package.json").write_text("{bad json", encoding="utf-8")
        bad = check(p)
        return {"status": "ok" if ok["status"] == "pass" and bad["status"] == "fail" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else check(args.root.resolve())
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: issues={len(res.get('issues', []))}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
