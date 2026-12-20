#!/usr/bin/env python3
"""Scan repository text files for high-confidence leaked secrets without printing values. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".next", "dist", "build", "__pycache__", ".venv", ".pytest_cache"}
TEXT_EXTS = {".py", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".json", ".yml", ".yaml", ".toml", ".env", ".sh", ".ps1", ".md", ".toon", ".sql", ".php"}
PATTERNS = [
    ("private_key_block", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_pat", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}\b")),
    ("stripe_live_key", re.compile(r"\bsk_live_[A-Za-z0-9]{16,}\b")),
    ("supabase_secret", re.compile(r"\bsb_secret_[A-Za-z0-9_-]{16,}\b")),
    ("public_secret_var", re.compile(r"\bNEXT_PUBLIC_[A-Z0-9_]*(?:SERVICE_ROLE|SECRET|PRIVATE_KEY|ADMIN_PASSWORD)[A-Z0-9_]*\b")),
]


def scan(root: Path) -> dict:
    if not root.is_dir():
        return {"status": "fail", "findings": [], "issues": [f"not a directory: {root}"]}
    findings = []
    scanned = 0
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        parts = set(p.relative_to(root).parts)
        if parts & SKIP_DIRS:
            continue
        if p.suffix.lower() not in TEXT_EXTS and not p.name.startswith(".env"):
            continue
        if p.name.startswith(".env") and p.name != ".env.example":
            continue  # Never read real .env secret files
        scanned += 1
        rel = p.relative_to(root).as_posix()
        for lineno, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for kind, rx in PATTERNS:
                if rx.search(line):
                    findings.append({"kind": kind, "file": rel, "line": lineno})
    return {"status": "fail" if findings else "pass", "files_scanned": scanned, "findings": findings}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "clean.py").write_text("x = 1\n", encoding="utf-8")
        ok = scan(p)
        (p / "leak.ts").write_text("const k = process.env.NEXT_PUBLIC_SERVICE_ROLE_KEY;\n", encoding="utf-8")
        bad = scan(p)
        return {"status": "ok" if ok["status"] == "pass" and bad["status"] == "fail" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else scan(args.root.resolve())
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: findings={len(res.get('findings', []))}")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
