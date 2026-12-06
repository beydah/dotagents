#!/usr/bin/env python3
"""Scan a repository for secrets, private paths and sensitive files before it goes public. Read-only.

Candidate files come from `git ls-files` (tracked + untracked-but-not-ignored) when the root is a
Git repository, otherwise from a directory walk. Findings never echo the secret value: only the
file, line number and rule are reported.

Rules (fail)
  sensitive-file    tracked `.env`/`.env.*` (not *.example), *.pem, *.key, *.p12, id_rsa, id_ed25519,
                    credentials/secrets files
  private-key       PEM private key block
  cloud-key         AWS access key id, GitHub/Slack/OpenAI/Anthropic-style tokens, Google API key
  assignment        `password|secret|token|api_key = "<16+ chars>"` style literal assignments
Rules (warn)
  local-path        absolute user paths such as C:\\Users\\<name>\\, /home/<name>/, /Users/<name>/
  email             e-mail addresses that are not on a placeholder domain (example.com, example.org, ...)
  deny-term         any `--deny-term` word (case-insensitive), e.g. private project or person names
  gitignore         missing `.env` entry in .gitignore

A line containing `privacy-ignore` is skipped. Status: pass | warn | fail.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".pytest_cache", ".venv", "venv", "dist", "build"}
BINARY_EXT = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz", ".mp4", ".mp3",
              ".woff", ".woff2", ".ttf", ".pyc", ".xlsx", ".docx"}
MAX_BYTES = 1_000_000
SENSITIVE_NAMES = {"id_rsa", "id_ed25519", "id_ecdsa", "pass.txt", "passwords.txt"}
SENSITIVE_EXT = {".pem", ".key", ".p12", ".pfx"}
PLACEHOLDER_DOMAINS = ("example.com", "example.org", "example.net", "localhost", "users.noreply.github.com",
                       "anthropic.com", "noreply.github.com")
SECRET_RULES = [
    ("private-key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----")),
    ("cloud-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("cloud-key", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("cloud-key", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b")),
    ("cloud-key", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("cloud-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("assignment", re.compile(r"""(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)\b\s*[:=]\s*["'][^"'\s]{16,}["']""")),
]
WARN_RULES = [
    ("local-path", re.compile(r"[A-Za-z]:\\Users\\[^\\\s\"'<>]+|/home/[a-z][a-z0-9_-]+/|/Users/[A-Za-z][A-Za-z0-9_-]+/")),
]
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")


def sensitive_name(rel: str) -> bool:
    name = rel.replace("\\", "/").rsplit("/", 1)[-1].lower()
    if name.endswith((".example", ".sample", ".template")):
        return False
    if name == ".env" or name.startswith(".env."):
        return True
    if name in SENSITIVE_NAMES or Path(name).suffix in SENSITIVE_EXT:
        return True
    if Path(name).suffix in {".py", ".md", ".js", ".ts", ".rst"}:
        return False
    return bool(re.search(r"(^|[._-])(secrets?|credentials?)([._-]|$)", name))


def list_files(root: Path) -> list[str]:
    if (root / ".git").exists():
        r = subprocess.run(["git", "-C", str(root), "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0:
            return sorted(f for f in r.stdout.split("\0") if f and (root / f).is_file())
    out = []
    for cur, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        out += [str((Path(cur) / f).relative_to(root)).replace("\\", "/") for f in files]
    return sorted(out)


def scan_text(rel: str, text: str, deny_terms: list[str]) -> list[dict]:
    hits = []
    deny = [(t, re.compile(re.escape(t), re.I)) for t in deny_terms]
    for n, line in enumerate(text.splitlines(), 1):
        if "privacy-ignore" in line:
            continue
        for rule, rx in SECRET_RULES:
            if rx.search(line):
                hits.append({"level": "fail", "rule": rule, "file": rel, "line": n})
        for rule, rx in WARN_RULES:
            if rx.search(line):
                hits.append({"level": "warn", "rule": rule, "file": rel, "line": n})
        for m in EMAIL.finditer(line):
            domain = m.group(1).lower()
            if not any(domain == allowed or domain.endswith("." + allowed) for allowed in PLACEHOLDER_DOMAINS):
                hits.append({"level": "warn", "rule": "email", "file": rel, "line": n})
        for term, rx in deny:
            if rx.search(line):
                hits.append({"level": "warn", "rule": "deny-term", "file": rel, "line": n, "term_index": deny_terms.index(term)})
    return hits


def audit(root: Path, deny_terms: list[str] | None = None) -> dict:
    root = Path(root).resolve()
    deny_terms = deny_terms or []
    if not root.is_dir():
        return {"status": "fail", "root": str(root), "findings": [], "scanned": 0, "issues": [f"not a directory: {root}"]}
    findings: list[dict] = []
    files = list_files(root)
    scanned = 0
    for rel in files:
        if sensitive_name(rel):
            findings.append({"level": "fail", "rule": "sensitive-file", "file": rel, "line": 0})
        p = root / rel
        if p.suffix.lower() in BINARY_EXT or any(part in SKIP_DIRS for part in Path(rel).parts):
            continue
        try:
            if p.stat().st_size > MAX_BYTES:
                continue
            text = p.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        scanned += 1
        findings += scan_text(rel, text, deny_terms)
    gi = root / ".gitignore"
    if (root / ".git").exists() and not (gi.is_file() and re.search(r"^/?\.env\b", gi.read_text(encoding="utf-8", errors="replace"), re.M)):
        findings.append({"level": "warn", "rule": "gitignore", "file": ".gitignore", "line": 0})
    fails = sum(f["level"] == "fail" for f in findings)
    warns = sum(f["level"] == "warn" for f in findings)
    return {"status": "fail" if fails else "warn" if warns else "pass", "root": str(root), "scanned": scanned,
            "counts": {"fail": fails, "warn": warns}, "findings": findings, "issues": []}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--deny-term", action="append", default=[], help="private word to flag (repeatable)")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res = audit(a.root, a.deny_term)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"status: {res['status']} ({res['scanned']} files scanned)")
        for f in res["findings"]:
            print(f"  [{f['level']}] {f['file']}:{f['line']} {f['rule']}")
    return 1 if res["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
