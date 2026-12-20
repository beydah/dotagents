#!/usr/bin/env python3
"""Verify that a CLI wrapper directory includes entrypoint, README and tests. Read-only."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def check_dir(root: Path) -> dict:
    issues: list[str] = []
    py_files = [p for p in root.rglob("*.py") if "__pycache__" not in p.parts]
    tests = [p for p in py_files if p.name.startswith("test_")]
    clis = [p for p in py_files if not p.name.startswith("test_")]
    if not clis:
        issues.append("no CLI implementation .py file found")
    if not tests:
        issues.append("no smoke test file (test_*.py) found")
    if not any((root / name).is_file() for name in ("README.md", "SKILL.md")):
        issues.append("missing README.md or SKILL.md usage doc")
    return {"status": "fail" if issues else "pass", "cli_files": len(clis), "test_files": len(tests), "issues": issues}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dir", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "required": ["cli.py", "test_*.py", "README.md|SKILL.md"]}
    elif not a.dir or not a.dir.is_dir():
        res = {"status": "fail", "issues": ["wrapper directory missing"]}
    else:
        res = check_dir(a.dir)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('issues', [])}")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
