#!/usr/bin/env python3
"""Check a Python CLI script for agent-ready contract basics (--json, argparse, status, no input()). Read-only."""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path


def inspect_cli(path: Path) -> dict:
    txt = path.read_text(encoding="utf-8", errors="replace")
    issues: list[str] = []
    if "argparse" not in txt and "click" not in txt and "typer" not in txt:
        issues.append("no standard CLI parser detected (argparse/click/typer)")
    if "--json" not in txt:
        issues.append("missing --json flag for machine-readable output")
    if '"status"' not in txt and "'status'" not in txt:
        issues.append("missing explicit status key in output payload")
    try:
        tree = ast.parse(txt)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "input":
                issues.append("interactive input() call found; blocks non-interactive automation")
                break
    except SyntaxError as exc:
        issues.append(f"syntax error: {exc}")
    return {"status": "fail" if issues else "pass", "script": path.name, "issues": issues}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--script", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        own = inspect_cli(Path(__file__))
        res = {"status": "ok" if own["status"] == "pass" else "fail", "self_check": own}
    elif not a.script or not a.script.is_file():
        res = {"status": "fail", "issues": ["script file missing"]}
    else:
        res = inspect_cli(a.script)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('issues', [])}")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
