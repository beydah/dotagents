#!/usr/bin/env python3
"""Probe local Blender installation without side effects. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys


def parse_version(text: str) -> str | None:
    m = re.search(r"Blender\s+(\d+\.\d+(?:\.\d+)?)", text)
    return m.group(1) if m else None


def probe(binary: str | None = None) -> dict:
    exe = binary or shutil.which("blender")
    if not exe:
        return {"status": "warn", "installed": False, "binary": None, "version": None,
                "note": "blender not found in PATH; headless spec-only mode available"}
    try:
        p = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=8)
        ver = parse_version(p.stdout + "\n" + p.stderr)
        return {"status": "pass" if p.returncode == 0 and ver else "warn",
                "installed": p.returncode == 0, "binary": exe, "version": ver}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"status": "warn", "installed": False, "binary": exe, "version": None, "error": str(exc)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--binary", help="explicit blender executable path")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        v = parse_version("Blender 4.2.1 LTS\nbuild date: 2024-08-19")
        res = {"status": "ok" if v == "4.2.1" else "fail", "parsed": v}
    else:
        res = probe(a.binary)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: blender={res.get('version')}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
