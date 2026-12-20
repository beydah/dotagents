#!/usr/bin/env python3
"""Evaluate Core Web Vitals (LCP, INP, CLS, TTFB) against standard budgets. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BUDGETS = {
    "lcp_ms": (2500.0, 4000.0),
    "inp_ms": (200.0, 500.0),
    "cls": (0.1, 0.25),
    "ttfb_ms": (800.0, 1800.0),
}


def load_metrics(path: Path) -> dict[str, float]:
    if path.suffix.lower() == ".json":
        return {k: float(v) for k, v in json.loads(path.read_text(encoding="utf-8")).items() if k in BUDGETS}
    out: dict[str, float] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            k = k.strip()
            if k in BUDGETS:
                out[k] = float(v.strip())
    return out


def grade(metrics: dict[str, float]) -> dict:
    fails, warns = [], []
    for k, val in metrics.items():
        good, poor = BUDGETS[k]
        if val > poor:
            fails.append(f"{k}={val} > poor threshold {poor}")
        elif val > good:
            warns.append(f"{k}={val} > good threshold {good}")
    status = "fail" if fails else ("warn" if warns else "pass")
    return {"status": status, "metrics": metrics, "fails": fails, "warnings": warns}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--metrics", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        g = grade({"lcp_ms": 1400.0, "inp_ms": 90.0, "cls": 0.02, "ttfb_ms": 200.0})
        b = grade({"lcp_ms": 5200.0, "cls": 0.4})
        res = {"status": "ok" if g["status"] == "pass" and b["status"] == "fail" else "fail"}
    elif not a.metrics or not a.metrics.is_file():
        res = {"status": "fail", "fails": ["metrics file missing"]}
    else:
        res = grade(load_metrics(a.metrics))
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: fails={len(res.get('fails', []))}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
