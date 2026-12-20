#!/usr/bin/env python3
"""Audit SKILL.md files for progressive disclosure (line count <= 250, references mapped). Read-only."""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path


def scan(skills_dir: Path, max_lines: int = 250) -> dict:
    if not skills_dir.is_dir():
        return {"status": "fail", "issues": [f"not a directory: {skills_dir}"]}
    warnings = []
    checked = 0
    for d in sorted(p for p in skills_dir.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()):
        checked += 1
        txt = (d / "SKILL.md").read_text(encoding="utf-8", errors="replace")
        n_lines = len(txt.splitlines())
        if n_lines > max_lines:
            warnings.append({"skill": d.name, "issue": f"SKILL.md has {n_lines} lines (> {max_lines})"})
        if "references/" not in txt and (d / "references").is_dir():
            warnings.append({"skill": d.name, "issue": "SKILL.md does not point to references/ files"})
    return {"status": "warn" if warnings else "pass", "skills_checked": checked, "warnings": warnings}


def selftest() -> dict:
    with tempfile.TemporaryDirectory() as td:
        p = Path(td)
        (p / "ok" / "references").mkdir(parents=True)
        (p / "ok" / "SKILL.md").write_text("---\nname: ok\ndescription: x\n---\nRead `references/a.toon`.\n", encoding="utf-8")
        ok = scan(p, max_lines=20)
        (p / "big" / "references").mkdir(parents=True)
        (p / "big" / "SKILL.md").write_text("line\n" * 30, encoding="utf-8")
        warn = scan(p, max_lines=20)
        return {"status": "ok" if ok["status"] == "pass" and warn["status"] == "warn" else "fail", "selftest": True}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--skills-dir", type=Path, default=Path("skills"))
    ap.add_argument("--max-lines", type=int, default=250)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)
    res = selftest() if args.selftest else scan(args.skills_dir.resolve(), args.max_lines)
    print(json.dumps(res, ensure_ascii=False, indent=2) if args.json else f"{res['status']}: warnings={len(res.get('warnings', []))}")
    return 0 if res["status"] in ("ok", "pass", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
