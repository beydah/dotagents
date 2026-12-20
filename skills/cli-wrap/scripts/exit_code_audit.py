#!/usr/bin/env python3
"""Audit a Python CLI script for explicit exit codes and absence of silent swallowed exceptions. Read-only."""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path


def audit_exits(path: Path) -> dict:
    txt = path.read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(txt)
    issues: list[str] = []
    has_exit = "sys.exit" in txt or "raise SystemExit" in txt
    if not has_exit:
        issues.append("no sys.exit or SystemExit call found")
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                issues.append(f"silent except: pass at line {node.lineno}")
    return {"status": "fail" if issues else "pass", "script": path.name, "issues": issues}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--script", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        own = audit_exits(Path(__file__))
        res = {"status": "ok" if own["status"] == "pass" else "fail"}
    elif not a.script or not a.script.is_file():
        res = {"status": "fail", "issues": ["script file missing"]}
    else:
        res = audit_exits(a.script)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('issues', [])}")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
