#!/usr/bin/env python3
"""Check triangle, object and texture budgets against target 3D profile. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROFILES = {
    "web_glb": {"max_tris": 50000, "max_objects": 40, "max_tex_px": 2048},
    "mobile_ar": {"max_tris": 35000, "max_objects": 25, "max_tex_px": 2048},
    "realtime_game": {"max_tris": 120000, "max_objects": 80, "max_tex_px": 4096},
    "hero_render": {"max_tris": 500000, "max_objects": 200, "max_tex_px": 4096},
}


def evaluate(profile: str, tris: int, objects: int, tex_px: int) -> dict:
    if profile not in PROFILES:
        return {"status": "fail", "issues": [f"unknown profile: {profile}"]}
    lim = PROFILES[profile]
    issues = []
    if tris > lim["max_tris"]:
        issues.append(f"triangles {tris} > limit {lim['max_tris']}")
    if objects > lim["max_objects"]:
        issues.append(f"objects {objects} > limit {lim['max_objects']}")
    if tex_px > lim["max_tex_px"]:
        issues.append(f"texture {tex_px}px > limit {lim['max_tex_px']}px")
    return {"status": "fail" if issues else "pass", "profile": profile, "limits": lim, "issues": issues}


def parse_spec(path: Path) -> tuple[str, int, int, int]:
    kv = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if ":" in line and "[" not in line.split(":", 1)[0]:
            k, v = line.split(":", 1)
            kv[k.strip()] = v.strip().strip('"\'')
    return (kv.get("profile", "web_glb"), int(kv.get("triangles_est", "0")),
            int(kv.get("objects_est", "0")), int(kv.get("textures_max_px", "1024")))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", type=Path)
    ap.add_argument("--profile", default="web_glb")
    ap.add_argument("--tris", type=int, default=0)
    ap.add_argument("--objects", type=int, default=0)
    ap.add_argument("--tex-px", type=int, default=1024)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        p = evaluate("web_glb", 20000, 10, 2048)
        f = evaluate("web_glb", 90000, 10, 2048)
        res = {"status": "ok" if p["status"] == "pass" and f["status"] == "fail" else "fail"}
    elif a.spec and a.spec.is_file():
        res = evaluate(*parse_spec(a.spec))
    else:
        res = evaluate(a.profile, a.tris, a.objects, a.tex_px)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('issues', [])}")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
