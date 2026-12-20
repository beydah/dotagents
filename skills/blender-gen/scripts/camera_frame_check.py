#!/usr/bin/env python3
"""Verify camera focal length, subject frame fill ratio and clipping planes. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SENSOR_H_MM = 24.0  # full-frame 36x24 vertical sensor


def check_frame(focal_mm: float, distance_m: float, subject_h_m: float,
                clip_start_m: float = 0.01, clip_end_m: float = 100.0) -> dict:
    issues: list[str] = []
    if focal_mm <= 0 or distance_m <= 0 or subject_h_m <= 0:
        return {"status": "fail", "fill_ratio": 0.0, "issues": ["non-positive camera geometry parameter"]}
    visible_h = distance_m * (SENSOR_H_MM / focal_mm)
    fill = round(subject_h_m / visible_h, 3)
    if fill < 0.35:
        issues.append(f"subject too small in frame (fill={fill}, target 0.55..0.78)")
    elif fill > 0.88:
        issues.append(f"subject risks edge cropping (fill={fill}, target 0.55..0.78)")
    if clip_start_m < 0.005:
        issues.append(f"clip_start too small ({clip_start_m}m); depth precision risk")
    if clip_end_m <= distance_m * 1.5:
        issues.append(f"clip_end ({clip_end_m}m) too close to subject distance ({distance_m}m)")
    status = "fail" if issues else ("warn" if not (0.50 <= fill <= 0.80) else "pass")
    return {"status": status, "fill_ratio": fill, "visible_height_m": round(visible_h, 3), "issues": issues}


def parse_spec(path: Path) -> tuple[float, float, float, float, float]:
    kv = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if ":" in line and "[" not in line.split(":", 1)[0]:
            k, v = line.split(":", 1)
            kv[k.strip()] = v.strip().strip('"\'')
    return (float(kv.get("camera_focal_mm", "50")), float(kv.get("camera_distance_m", "1.0")),
            float(kv.get("subject_height_m", "0.3")), float(kv.get("clip_start_m", "0.01")),
            float(kv.get("clip_end_m", "100.0")))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", type=Path)
    ap.add_argument("--focal-mm", type=float, default=65.0)
    ap.add_argument("--distance-m", type=float, default=1.1)
    ap.add_argument("--subject-h-m", type=float, default=0.3)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        ok = check_frame(65.0, 1.1, 0.3)
        bad = check_frame(85.0, 0.3, 0.5)
        res = {"status": "ok" if ok["status"] == "pass" and bad["status"] == "fail" else "fail",
               "ok_fill": ok["fill_ratio"], "bad_fill": bad["fill_ratio"]}
    elif a.spec and a.spec.is_file():
        res = check_frame(*parse_spec(a.spec))
    else:
        res = check_frame(a.focal_mm, a.distance_m, a.subject_h_m)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: fill={res.get('fill_ratio')}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
