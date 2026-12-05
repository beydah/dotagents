#!/usr/bin/env python3
"""Audit role folders (`roles/<NN_role-name>/`) against the role contract. Read-only.

Contract
  * folder name matches `NN_kebab-name` (e.g. 01_product-manager)
  * required files: AGENT.md, RULES.md, KNOWLEDGE.md, MEMORY.md, TASKS.md (all non-empty)
  * optional: PLAN.md and PLAN-archive.md; anything else is reported as an extra (warn)
  * forbidden legacy files: README.md, HOBBY.md, ENVIRONMENT.md, RESEARCH.md
  * MEMORY.md is append-only: dated entries (`## YYYY-MM-DD` or `- YYYY-MM-DD`) must not go
    backwards in time (warn)
  * RULES.md should contain at least one bullet

`--root` may be the `.agents` folder, a project containing `.agents/`, or the `roles/` folder.
Status: pass | warn | fail.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REQUIRED = ("AGENT.md", "RULES.md", "KNOWLEDGE.md", "MEMORY.md", "TASKS.md")
OPTIONAL = ("PLAN.md", "PLAN-archive.md")
FORBIDDEN = ("readme.md", "hobby.md", "environment.md", "research.md")
NAME = re.compile(r"^\d{2}_[a-z0-9]+(-[a-z0-9]+)*$")
DATE = re.compile(r"^(?:#{1,4}\s*|[-*]\s*)\[?(\d{4}-\d{2}-\d{2})")


def roles_dir(root: Path) -> Path:
    root = Path(root).resolve()
    for cand in (root / ".agents" / "roles", root / "roles"):
        if cand.is_dir():
            return cand
    return root


def audit_role(role: Path) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    if not NAME.match(role.name):
        out.append(("warn", f"folder name '{role.name}' is not NN_kebab-name"))
    files = {f.name.lower(): f.name for f in role.iterdir() if f.is_file()}
    for req in REQUIRED:
        f = role / req
        if not f.is_file():
            out.append(("fail", f"missing {req}"))
        elif not f.read_text(encoding="utf-8", errors="replace").strip():
            out.append(("fail", f"empty {req}"))
    for low in FORBIDDEN:
        if low in files:
            out.append(("fail", f"forbidden legacy file {files[low]}"))
    for name in files.values():
        if name not in REQUIRED + OPTIONAL and name.lower() not in FORBIDDEN:
            out.append(("warn", f"extra file {name}"))
    rules = role / "RULES.md"
    if rules.is_file() and rules.read_text(encoding="utf-8", errors="replace").strip():
        if not re.search(r"^\s*[-*]\s+\S", rules.read_text(encoding="utf-8", errors="replace"), re.M):
            out.append(("warn", "RULES.md has no bullet rules"))
    mem = role / "MEMORY.md"
    if mem.is_file():
        dates = [m.group(1) for line in mem.read_text(encoding="utf-8", errors="replace").splitlines()
                 if (m := DATE.match(line.strip()))]
        if dates != sorted(dates):
            out.append(("warn", "MEMORY.md dated entries are not chronological (append-only log)"))
    return out


def audit(root: Path) -> dict:
    rd = roles_dir(root)
    roles = sorted(p for p in rd.iterdir() if p.is_dir() and not p.name.startswith((".", "_"))) if rd.is_dir() else []
    issues, warnings, checked = [], [], []
    if not rd.is_dir():
        issues.append(f"roles directory missing: {rd}")
    elif not roles:
        warnings.append("no role folders found")
    for role in roles:
        checked.append(role.name)
        for level, msg in audit_role(role):
            (issues if level == "fail" else warnings).append(f"{role.name}: {msg}")
    return {"status": "fail" if issues else "warn" if warnings else "pass", "roles_dir": str(rd),
            "checked_roles": checked, "count": len(checked), "issues": issues, "warnings": warnings}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res = audit(a.root)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"status: {res['status']} ({res['count']} roles)")
        for m in res["issues"] + res["warnings"]:
            print(f"  - {m}")
    return 1 if res["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
