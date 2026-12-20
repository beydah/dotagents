#!/usr/bin/env python3
"""Cross-check tracking/analytics SDK dependencies against presence of a privacy policy or manifest. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

TRACKING_SDKS = ("@vercel/analytics", "posthog-js", "@sentry/nextjs", "@sentry/react-native", "firebase", "mixpanel", "amplitude")


def check(root: Path) -> dict:
    if not root.is_dir():
        return {"status": "fail", "issues": [f"not a directory: {root}"]}
    detected = []
    pkg = root / "package.json"
    if pkg.is_file():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
            deps = set((data.get("dependencies") or {}).keys()) | set((data.get("devDependencies") or {}).keys())
            detected = sorted(s for s in TRACKING_SDKS if s in deps)
        except json.JSONDecodeError:
            pass
    has_privacy_doc = any(
        "privacy" in p.name.lower() or "kvkk" in p.name.lower() or "gizlilik" in p.name.lower()
        for p in root.rglob("*")
        if p.is_file() and "node_modules" not in p.parts and ".git" not in p.parts
    )
    warnings = []
    if detected and not has_privacy_doc:
        warnings.append(f"telemetry/analytics SDKs {detected} found without a privacy/KVKK policy file in repo")
    return {"status": "warn" if warnings else "pass", "tracking_sdks": detected, "has_privacy_doc": has_privacy_doc, "warnings": warnings}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "package.json").write_text(json.dumps({"dependencies": {"posthog-js": "1.0.0"}}), encoding="utf-8")
        warn = check(p)
        (p / "PRIVACY.md").write_text("# Privacy\n", encoding="utf-8")
        ok = check(p)
        return {"status": "ok" if warn["status"] == "warn" and ok["status"] == "pass" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else check(args.root.resolve())
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: sdks={len(res.get('tracking_sdks', []))}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
