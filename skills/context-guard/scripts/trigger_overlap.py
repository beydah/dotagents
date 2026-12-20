#!/usr/bin/env python3
"""Detect high lexical overlap across sibling skill descriptions to prevent routing collisions. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from pathlib import Path

STOP = {"the", "and", "for", "with", "use", "when", "not", "this", "that", "from", "into", "your", "only", "each", "are", "can", "file", "files", "skill", "skills"}


def tokens(text: str) -> set[str]:
    # Ignore negative exclusion clause ("Not for ...") when checking positive trigger overlap
    pos = re.split(r"\bNot for\b", text, maxsplit=1, flags=re.I)[0]
    return {w for w in re.findall(r"[a-z0-9]{3,}", pos.lower()) if w not in STOP}


def parse_desc(path: Path) -> str:
    txt = path.read_text(encoding="utf-8", errors="replace")
    if not txt.startswith("---"):
        return ""
    end = txt.find("\n---", 3)
    block = txt[3:end] if end > 0 else ""
    lines = block.splitlines()
    for i, l in enumerate(lines):
        if l.startswith("description:"):
            val = l.split(":", 1)[1].strip()
            if val in (">", "|"):
                out = []
                for nxt in lines[i + 1:]:
                    if nxt.startswith((" ", "\t")):
                        out.append(nxt.strip())
                    else:
                        break
                return " ".join(out)
            return val.strip('"\'')
    return ""


def scan(skills_dir: Path, threshold: float = 0.45) -> dict:
    if not skills_dir.is_dir():
        return {"status": "fail", "issues": [f"not a directory: {skills_dir}"]}
    items = []
    for d in sorted(p for p in skills_dir.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()):
        items.append((d.name, tokens(parse_desc(d / "SKILL.md"))))
    overlaps = []
    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, ta = items[i]
            b, tb = items[j]
            union = ta | tb
            if not union:
                continue
            jaccard = round(len(ta & tb) / len(union), 3)
            if jaccard >= threshold:
                overlaps.append({"a": a, "b": b, "jaccard": jaccard, "shared": sorted(ta & tb)[:8]})
    return {"status": "warn" if overlaps else "pass", "skills_checked": len(items), "overlaps": overlaps}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        for n, d in [("a", "Audit PostgreSQL migrations and RLS policies."), ("b", "Compose audio music beds and SFX mixes.")]:
            (p / n).mkdir()
            (p / n / "SKILL.md").write_text(f"---\nname: {n}\ndescription: {d}\n---\n", encoding="utf-8")
        ok = scan(p)
        (p / "c").mkdir()
        (p / "c" / "SKILL.md").write_text("---\nname: c\ndescription: Audit PostgreSQL migrations and RLS policies fast.\n---\n", encoding="utf-8")
        warn = scan(p)
        return {"status": "ok" if ok["status"] == "pass" and warn["status"] == "warn" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skills-dir", type=Path, default=Path("skills"))
    ap.add_argument("--threshold", type=float, default=0.45)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else scan(args.skills_dir.resolve(), args.threshold)
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: overlaps={len(res.get('overlaps', []))}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
