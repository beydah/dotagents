#!/usr/bin/env python3
"""Validate a blender-gen scene specification file (.toon or .json). Read-only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REQUIRED = ("mode", "profile", "engine", "resolution_w", "resolution_h", "subject_height_m")
VALID_MODES = {"code", "generative"}
VALID_ENGINES = {"CYCLES", "BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"}


def load_kv(path: Path) -> dict[str, str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    if path.suffix.lower() == ".json":
        return {k: str(v) for k, v in json.loads(text).items()}
    out: dict[str, str] = {}
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or ":" not in s:
            continue
        k, v = s.split(":", 1)
        if "[" in k or "{" in k:
            continue
        out[k.strip()] = v.strip().strip('"\'')
    return out


def check_spec(data: dict[str, str]) -> dict:
    issues: list[str] = []
    for k in REQUIRED:
        if not data.get(k):
            issues.append(f"missing required field: {k}")
    if data.get("mode") and data["mode"] not in VALID_MODES:
        issues.append(f"invalid mode: {data['mode']}")
    if data.get("engine") and data["engine"] not in VALID_ENGINES:
        issues.append(f"invalid engine: {data['engine']}")
    try:
        w, h = int(data.get("resolution_w", "0")), int(data.get("resolution_h", "0"))
        if w < 256 or h < 256 or w > 7680 or h > 4320:
            issues.append(f"resolution out of bounds: {w}x{h}")
    except ValueError:
        issues.append("non-integer resolution")
    try:
        sh = float(data.get("subject_height_m", "0"))
        if sh <= 0 or sh > 500:
            issues.append(f"subject_height_m out of metric bounds: {sh}")
    except ValueError:
        issues.append("non-numeric subject_height_m")
    return {"status": "fail" if issues else "pass", "issues": issues, "fields": len(data)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", type=Path, help="path to scene-spec.toon or .json")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        ok = check_spec({"mode": "code", "profile": "web_glb", "engine": "CYCLES",
                         "resolution_w": "1920", "resolution_h": "1080", "subject_height_m": "0.3"})
        res = {"status": "ok" if ok["status"] == "pass" else "fail", "sample": ok}
    elif not a.spec or not a.spec.is_file():
        res = {"status": "fail", "issues": ["spec file missing"]}
    else:
        res = check_spec(load_kv(a.spec))
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {len(res.get('issues', []))} issue(s)")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
