#!/usr/bin/env python3
"""Estimate startup token cost of AGENTS.md and skill discovery frontmatter (~4 chars/token). Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path


def parse_desc(text: str) -> str:
    if not text.startswith("---"):
        return ""
    end = text.find("\n---", 3)
    if end < 0:
        return ""
    lines = text[3:end].splitlines()
    for i, line in enumerate(lines):
        if line.startswith("description:"):
            val = line.split(":", 1)[1].strip()
            if val in (">", "|", ">-", "|-"):
                out = []
                for nxt in lines[i + 1:]:
                    if nxt.startswith((" ", "\t")):
                        out.append(nxt.strip())
                    else:
                        break
                return " ".join(out)
            return val.strip('"\'')
    return ""


def measure(root: Path) -> dict:
    if not root.is_dir():
        return {"status": "fail", "issues": [f"not a directory: {root}"]}
    agents_md = root / "AGENTS.md"
    agents_chars = len(agents_md.read_text(encoding="utf-8", errors="replace")) if agents_md.is_file() else 0
    sk_dir = root / "skills" if (root / "skills").is_dir() else root / ".agents" / "skills"
    desc_chars = 0
    skills = 0
    over_limit = []
    if sk_dir.is_dir():
        for d in sorted(p for p in sk_dir.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()):
            skills += 1
            desc = parse_desc((d / "SKILL.md").read_text(encoding="utf-8", errors="replace"))
            desc_chars += len(d.name) + len(desc)
            if len(desc) > 1024:
                over_limit.append({"skill": d.name, "chars": len(desc)})
    est_tokens = (agents_chars + desc_chars) // 4
    status = "fail" if over_limit else "warn" if est_tokens > 8000 else "pass"
    return {
        "status": status,
        "skills": skills,
        "agents_md_chars": agents_chars,
        "discovery_chars": desc_chars,
        "estimated_startup_tokens": est_tokens,
        "over_1024_descriptions": over_limit,
    }


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "AGENTS.md").write_text("# Agents\nShort.\n", encoding="utf-8")
        (p / "skills" / "demo").mkdir(parents=True)
        (p / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\ndescription: Short trigger.\n---\n", encoding="utf-8")
        ok = measure(p)
        (p / "skills" / "demo" / "SKILL.md").write_text(f"---\nname: demo\ndescription: {'x' * 1100}\n---\n", encoding="utf-8")
        bad = measure(p)
        return {"status": "ok" if ok["status"] == "pass" and bad["status"] == "fail" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path("."))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else measure(args.root.resolve())
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: est_tokens={res.get('estimated_startup_tokens', 0)}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
