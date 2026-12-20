#!/usr/bin/env python3
"""Compact a verbose log file into signal lines (errors, warnings, summary counts). Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

SIGNAL_RE = re.compile(r"\b(ERROR|FAIL|FAILED|FATAL|WARN|WARNING|Traceback|Exception|AssertionError)\b", re.I)


def compact(path: Path, max_signals: int = 40) -> dict:
    if not path.is_file():
        return {"status": "fail", "issues": [f"file not found: {path}"]}
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    signals = []
    seen: dict[str, int] = {}
    for l in lines:
        s = l.strip()
        if not s:
            continue
        if SIGNAL_RE.search(s):
            if s not in seen:
                seen[s] = 1
                if len(signals) < max_signals:
                    signals.append(s[:200])
            else:
                seen[s] += 1
    out_signals = [f"{s} (x{seen[s]})" if seen[s] > 1 else s for s in signals]
    saved_pct = round((1 - (len(out_signals) / max(len(lines), 1))) * 100, 1)
    return {
        "status": "ok",
        "total_lines": len(lines),
        "signal_lines": len(out_signals),
        "reduction_pct": saved_pct,
        "signals": out_signals,
        "tail": [l.strip()[:160] for l in lines[-3:] if l.strip()],
    }


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / "build.log"
        p.write_text(("ok line\n" * 50) + "ERROR: boom\nERROR: boom\nDone\n", encoding="utf-8")
        res = compact(p)
        ok = res["status"] == "ok" and res["signal_lines"] == 1 and "(x2)" in res["signals"][0]
        return {"status": "ok" if ok else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--file", type=Path)
    ap.add_argument("--max-signals", type=int, default=40)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else (compact(args.file, args.max_signals) if args.file else {"status": "fail", "issues": ["--file required"]})
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: {res.get('signal_lines', 0)}/{res.get('total_lines', 0)} lines")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
