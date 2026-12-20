#!/usr/bin/env python3
"""Check dependency manifests have matching lockfiles and avoid wildcard versions. Read-only."""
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
    pkg = root / "package.json"
    if pkg.is_file():
        locks = [n for n in ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb") if (root / n).is_file()]
        if not locks:
            warnings.append("package.json present without a lockfile")
        elif len(locks) > 1:
            warnings.append(f"multiple JS lockfiles present: {locks}")
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
            for sec in ("dependencies", "devDependencies"):
                for dep, ver in (data.get(sec) or {}).items():
                    if str(ver).strip() in ("*", "latest"):
                        issues.append(f"unpinned version for {dep}: {ver!r}")
        except json.JSONDecodeError as exc:
            issues.append(f"invalid package.json: {exc}")
    return {"status": "fail" if issues else "warn" if warnings else "pass", "issues": issues, "warnings": warnings}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "package.json").write_text(json.dumps({"dependencies": {"zod": "3.24.0"}}), encoding="utf-8")
        (p / "package-lock.json").write_text("{}", encoding="utf-8")
        ok = check(p)
        (p / "package.json").write_text(json.dumps({"dependencies": {"zod": "latest"}}), encoding="utf-8")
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
