#!/usr/bin/env python3
"""Check that the canonical skills are present, well formed and identical to their installed copies.

For every skill (default: the canonical skills) it verifies:
  * `<skills-dir>/<name>/SKILL.md` exists with YAML frontmatter containing `name` (equal to the
    folder name) and a non-empty `description`;
  * no singular `output/` folder (the convention is `outputs/`) and no retired `state/` folder;
  * every synced file (SKILL.md and references/, scripts/, templates/, tests/) matches each
    installed copy under the global harness directories (~/.claude/skills, ~/.codex/skills,
    ~/.agents/skills, ~/.gemini/antigravity/skills); a copy missing a file counts as drift;
  * a leftover `state/` in an installed copy is a warning (`skill_sync.py --prune` removes it
    when empty).
Skills that are not canonical are reported as extras (warning only). Read-only.

Status: pass | warn (missing installs or extras) | fail (malformed skill, missing canonical
skill with --require-all, or drifted copy).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

CANONICAL_SKILLS = (
    "plan-loop", "welcome", "goodbye", "sup", "content-loop", "search-audit",
    "site-check-up", "ui-optimization", "artifact-gen", "diagram-gen", "image-gen",
    "video-gen", "audio-gen", "music-gen", "voice-gen", "speaker-gen", "ops-triage", "wp-live-change",
    "security-audit", "code-review", "debug-and-verify", "context-guard", "release-gate",
    "blender-gen", "codebase-rea", "web-research", "browser-qa", "cli-wrap",
    "canva-gen",
)
REPO = Path(__file__).resolve().parents[1]
SYNCED = ("references", "scripts", "templates", "tests")
IGNORED = {"__pycache__", ".pytest_cache", "node_modules"}
_FM = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)


def parse_frontmatter(text: str) -> dict[str, str]:
    m = _FM.match(text.lstrip("﻿"))
    if not m:
        return {}
    out: dict[str, str] = {}
    key = None
    for line in m.group(1).splitlines():
        kv = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if kv:
            key = kv.group(1)
            out[key] = kv.group(2).strip().strip("'\"")
            if out[key] in (">", "|", ">-", "|-"):
                out[key] = ""
        elif key and line.startswith((" ", "\t")):
            out[key] = (out[key] + " " + line.strip()).strip()
    return out


def md5(path: Path) -> str | None:
    try:
        return hashlib.md5(path.read_bytes()).hexdigest()
    except OSError:
        return None


def synced_files(skill: Path) -> list[str]:
    out = ["SKILL.md"]
    for sub in SYNCED:
        d = skill / sub
        if d.is_dir():
            out += sorted(p.relative_to(skill).as_posix() for p in d.rglob("*")
                          if p.is_file() and not set(p.parts) & IGNORED and p.suffix != ".pyc")
    return out


def installed_roots(home: Path) -> list[tuple[str, Path]]:
    return [
        ("claude", home / ".claude" / "skills"),
        ("codex", home / ".codex" / "skills"),
        ("agents", home / ".agents" / "skills"),
        ("gemini-cli", home / ".gemini" / "skills"),
        ("gemini-config", home / ".gemini" / "config" / "skills"),
        ("antigravity", home / ".gemini" / "antigravity" / "skills"),
    ]


def check(skills_dir: Path, home: Path, skills=CANONICAL_SKILLS, require_all: bool = False) -> dict:
    skills_dir, home = Path(skills_dir), Path(home)
    issues: list[str] = []
    warnings: list[str] = []
    report = []
    for name in skills:
        sk = skills_dir / name / "SKILL.md"
        entry = {"skill": name, "status": "pass", "installed": {}, "problems": []}
        if not sk.is_file():
            entry["status"] = "fail" if require_all else "missing"
            (issues if require_all else warnings).append(f"{name}: SKILL.md missing in {skills_dir}")
            report.append(entry)
            continue
        fm = parse_frontmatter(sk.read_text(encoding="utf-8", errors="replace"))
        if fm.get("name") != name:
            entry["problems"].append(f"frontmatter name {fm.get('name')!r} != folder {name!r}")
        if not fm.get("description"):
            entry["problems"].append("frontmatter description missing or empty")
        if (skills_dir / name / "output").is_dir():
            entry["problems"].append("singular output/ folder; use outputs/")
        if (skills_dir / name / "state").exists():
            entry["problems"].append("retired state/ folder; move its data into outputs/")
        rels = synced_files(skills_dir / name)
        digests = {rel: md5(skills_dir / name / rel) for rel in rels}
        for label, root in installed_roots(home):
            if not (root / name / "SKILL.md").is_file():
                continue
            if (root / name / "state").is_dir():
                warnings.append(f"{name}: leftover state/ in {label} copy (run skill_sync.py --prune)")
            same = all(md5(root / name / rel) == d for rel, d in digests.items())
            entry["installed"][label] = "same" if same else "drift"
            if not same:
                entry["problems"].append(f"installed copy differs: {label}")
        if not entry["installed"]:
            warnings.append(f"{name}: not installed globally")
        if entry["problems"]:
            entry["status"] = "fail"
            issues.extend(f"{name}: {p}" for p in entry["problems"])
        report.append(entry)
    if skills_dir.is_dir():
        extras = sorted(p.name for p in skills_dir.iterdir() if p.is_dir() and p.name not in CANONICAL_SKILLS
                        and not p.name.startswith((".", "_")))
        warnings.extend(f"extra non-canonical skill: {e}" for e in extras)
    else:
        issues.append(f"skills directory missing: {skills_dir}")
    status = "fail" if issues else "warn" if warnings else "pass"
    return {"status": status, "skills_dir": str(skills_dir), "skills": report, "issues": issues, "warnings": warnings}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skills-dir", type=Path, default=REPO / "skills")
    ap.add_argument("--home", type=Path, default=Path.home())
    ap.add_argument("--skill", action="append", help="limit to one skill (repeatable)")
    ap.add_argument("--require-all", action="store_true", help="a missing canonical skill is a failure")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res = check(a.skills_dir, a.home, tuple(a.skill) if a.skill else CANONICAL_SKILLS, a.require_all)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"status: {res['status']}")
        for e in res["skills"]:
            print(f"  {e['skill']}: {e['status']} {' '.join(e['problems'])}")
    return 1 if res["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
