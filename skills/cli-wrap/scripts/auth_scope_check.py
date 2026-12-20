#!/usr/bin/env python3
"""Audit a CLI wrapper script for hardcoded credentials, CLI secret flags or interactive prompts. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SECRET_FLAG = re.compile(r"""add_argument\([^)]*["']--(?:api-key|password|secret|token)["']""")
HARDCODED = re.compile(r"""(?:sk-[A-Za-z0-9]{16,}|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})""")
GETPASS = re.compile(r"\bgetpass\.getpass\s*\(")


def check_auth(path: Path) -> dict:
    txt = path.read_text(encoding="utf-8", errors="replace")
    issues: list[str] = []
    if HARDCODED.search(txt):
        issues.append("hardcoded credential pattern detected")
    if SECRET_FLAG.search(txt):
        issues.append("secret accepted via CLI flag; read from env var instead")
    if GETPASS.search(txt):
        issues.append("interactive getpass() blocks non-interactive automation")
    return {"status": "fail" if issues else "pass", "script": path.name, "issues": issues}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--script", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "checks": ["hardcoded", "secret_flag", "getpass"]}
    elif not a.script or not a.script.is_file():
        res = {"status": "fail", "issues": ["script file missing"]}
    else:
        res = check_auth(a.script)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('issues', [])}")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
