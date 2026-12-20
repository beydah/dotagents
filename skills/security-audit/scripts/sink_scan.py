#!/usr/bin/env python3
"""Flag dangerous code execution, injection, and unsafe deserialization sinks for review. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".next", "dist", "build", "__pycache__", ".venv", ".pytest_cache"}
CODE_EXTS = {".py", ".ts", ".tsx", ".js", ".mjs", ".php"}
SINKS = [
    ("shell_true", re.compile(r"subprocess\.[A-Za-z_]+\([^\n]*shell\s*=\s*True")),
    ("eval_exec", re.compile(r"(?<![A-Za-z0-9_.])(?:eval|exec)\s*\(")),
    ("dangerously_set_html", re.compile(r"dangerouslySetInnerHTML")),
    ("unsafe_yaml_load", re.compile(r"yaml\.load\([^\n)]*\)")),
    ("pickle_loads", re.compile(r"pickle\.loads?\(")),
    ("inner_html", re.compile(r"\.innerHTML\s*=")),
]


def scan(root: Path) -> dict:
    if not root.is_dir():
        return {"status": "fail", "candidates": [], "issues": [f"not a directory: {root}"]}
    candidates = []
    scanned = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix.lower() not in CODE_EXTS:
            continue
        if set(p.relative_to(root).parts) & SKIP_DIRS:
            continue
        scanned += 1
        rel = p.relative_to(root).as_posix()
        for lineno, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for kind, rx in SINKS:
                if kind == "unsafe_yaml_load" and "SafeLoader" in line:
                    continue
                if rx.search(line):
                    candidates.append({"kind": kind, "file": rel, "line": lineno})
    return {"status": "warn" if candidates else "pass", "files_scanned": scanned, "candidates": candidates[:200]}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "ok.py").write_text("import json\njson.loads('{}')\n", encoding="utf-8")
        ok = scan(p)
        (p / "bad.py").write_text("import subprocess\nsubprocess.run('ls', shell=True)\n", encoding="utf-8")
        warn = scan(p)
        return {"status": "ok" if ok["status"] == "pass" and warn["status"] == "warn" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else scan(args.root.resolve())
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: candidates={len(res.get('candidates', []))}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
