#!/usr/bin/env python3
"""Check Python files for oversized functions and excessive nesting depth (AST). Read-only."""
from __future__ import annotations

import argparse
import ast
import json
import sys
import tempfile
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", ".pytest_cache", "dist", "build"}


def max_depth(node: ast.AST, depth: int = 0) -> int:
    best = depth
    for child in ast.iter_child_nodes(node):
        inc = 1 if isinstance(child, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)) else 0
        best = max(best, max_depth(child, depth + inc))
    return best


def scan(root: Path, max_lines: int = 80, max_nest: int = 5) -> dict:
    if not root.is_dir():
        return {"status": "fail", "issues": [f"not a directory: {root}"]}
    findings = []
    scanned = 0
    for p in sorted(root.rglob("*.py")):
        if set(p.relative_to(root).parts) & SKIP_DIRS:
            continue
        scanned += 1
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        rel = p.relative_to(root).as_posix()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                span = (getattr(node, "end_lineno", node.lineno) - node.lineno) + 1
                nest = max_depth(node)
                if span > max_lines or nest > max_nest:
                    findings.append({"file": rel, "func": node.name, "lines": span, "nesting": nest})
    return {"status": "warn" if findings else "pass", "files_scanned": scanned, "findings": findings[:100]}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "clean.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
        ok = scan(p, max_lines=10, max_nest=2)
        (p / "deep.py").write_text("def f(x):\n    if x:\n        if x:\n            if x:\n                return 1\n", encoding="utf-8")
        warn = scan(p, max_lines=10, max_nest=2)
        return {"status": "ok" if ok["status"] == "pass" and warn["status"] == "warn" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--max-lines", type=int, default=80)
    ap.add_argument("--max-nest", type=int, default=5)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else scan(args.root.resolve(), args.max_lines, args.max_nest)
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: findings={len(res.get('findings', []))}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
