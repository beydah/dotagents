#!/usr/bin/env python3
"""Statically extract argparse flags and help strings from a Python CLI script using AST. Read-only."""
from __future__ import annotations

import argparse
import ast
import json
import sys
from pathlib import Path


def extract(path: Path) -> dict:
    tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    flags = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "add_argument":
            names = [arg.value for arg in node.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str)]
            kw = {k.arg: (k.value.value if isinstance(k.value, ast.Constant) else ast.unparse(k.value))
                  for k in node.keywords if k.arg}
            if names:
                flags.append({"flags": names, "action": kw.get("action"), "default": kw.get("default"),
                              "help": kw.get("help", "")})
    return {"status": "pass", "script": path.name, "flag_count": len(flags), "flags": flags}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--script", type=Path)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        ex = extract(Path(__file__))
        res = {"status": "ok" if ex["flag_count"] >= 3 else "fail", "flag_count": ex["flag_count"]}
    elif not a.script or not a.script.is_file():
        res = {"status": "fail", "flags": []}
    else:
        res = extract(a.script)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('flag_count', 0)} flag(s)")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
