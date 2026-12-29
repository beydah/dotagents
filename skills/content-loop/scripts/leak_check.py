#!/usr/bin/env python3
"""Scan content for leaks that must never reach publication.

Detects unreplaced placeholders, TODO/FIXME markers, lorem ipsum, prompt or
assistant phrasing, tool names, local hosts and paths, and credential-looking
strings. Any hit gives status fail. Read-only unless --write is given.
--lock FILE records what the judge approved: the SHA-256 of every --file (draft,
judge report, claim table). --verify FILE fails when one of them changed later,
so a draft edited after its score is not published by mistake.

Usage:
  python leak_check.py --file draft.md [--file other.md] --json
  python leak_check.py --file draft.md --file judge.toon --lock lock.json --write --json
  python leak_check.py --verify lock.json --json
  python leak_check.py --selftest --json
"""
import argparse
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

RULES = [
    ("placeholder", r"\{\{[^}]*\}\}|\[\[[^\]]*\]\]|\bXXX+\b|\bTBD\b|\bTK\b"),
    ("todo_marker", r"\b(TODO|FIXME|HACK)\b"),
    ("lorem_ipsum", r"lorem ipsum|dolor sit amet"),
    ("prompt_leak", r"\bas an ai\b|\blanguage model\b|\bsystem prompt\b|\bhere is the (revised|rewritten)\b|\bI cannot\b"),
    ("editor_note", r"\b(editor'?s? note|internal note|do not publish|draft only)\b"),
    ("local_host", r"https?://(localhost|127\.0\.0\.1|0\.0\.0\.0)|\bstaging\.|\.local\b"),
    ("local_path", r"\b[A-Za-z]:\\[^\s]+|(?<!\w)/(home|Users|var|etc)/[^\s]+"),
    ("secret_like", r"\b(sk|pk|ghp|xox[bp])[-_][A-Za-z0-9_-]{16,}|\bAKIA[0-9A-Z]{16}\b|(api[_-]?key|token|password)\s*[:=]\s*\S{6,}"),
]
COMPILED = [(name, re.compile(rx, re.I)) for name, rx in RULES]


def scan_text(text):
    hits = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for name, rx in COMPILED:
            m = rx.search(line)
            if m:
                hits.append({"line": lineno, "rule": name, "match": m.group(0)[:60]})
    return hits


def run(files):
    report, total = [], 0
    for f in files:
        p = Path(f)
        if not p.is_file():
            report.append({"file": f, "error": "not found", "hits": []})
            total += 1
            continue
        hits = scan_text(p.read_text(encoding="utf-8", errors="replace"))
        total += len(hits)
        report.append({"file": f, "hits": hits})
    return {"status": "fail" if total else "ok", "total_hits": total, "files": report}


def digest(path):
    """Line endings are ignored: git may change them without changing the text."""
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def lock(files, target, write=False):
    missing = [f for f in files if not Path(f).is_file()]
    if missing or len(files) < 2:
        return {"status": "fail", "error": f"not found: {missing}" if missing else "lock needs the draft and its judge report"}
    data = {"files": {Path(f).as_posix(): digest(f) for f in files}}
    if write:
        Path(target).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return {"status": "ok", "lock": str(target), "written": write, **data}


def verify(target):
    files = json.loads(Path(target).read_text(encoding="utf-8"))["files"]
    state = {f: "missing" if not Path(f).is_file() else ("same" if digest(f) == h else "changed") for f, h in files.items()}
    return {"status": "ok" if files and set(state.values()) == {"same"} else "fail", "lock": str(target), "files": state}


def selftest():
    dirty = "Intro text.\nTODO fix this\nVisit http://localhost:3000/x\nname: {{title}}\nAs an AI model I cannot."
    hits = scan_text(dirty)
    rules = {h["rule"] for h in hits}
    assert {"todo_marker", "local_host", "placeholder", "prompt_leak"} <= rules, rules
    with tempfile.TemporaryDirectory() as tmp:
        clean = Path(tmp) / "clean.md"
        clean.write_text("A clean paragraph about gardens.\n", encoding="utf-8")
        assert run([str(clean)])["status"] == "ok"
        report, target = Path(tmp) / "judge.toon", Path(tmp) / "lock.json"
        report.write_text("seo: 90\n", encoding="utf-8")
        assert lock([str(clean)], target)["status"] == "fail"
        assert lock([str(clean), str(report)], target, True)["status"] == "ok" and verify(target)["status"] == "ok"
        clean.write_bytes(clean.read_bytes().replace(b"\r\n", b"\n"))
        assert verify(target)["status"] == "ok"
        clean.write_text("Edited after the score.\n", encoding="utf-8")
        assert verify(target)["status"] == "fail"
    return {"status": "ok", "selftest": "leak_check"}


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows pipes default to the ANSI code page
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--file", action="append")
    p.add_argument("--lock", help="record the approved versions of all --file paths here (with --write)")
    p.add_argument("--verify", help="lock file to check before publishing")
    p.add_argument("--write", action="store_true")
    p.add_argument("--json", action="store_true")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args(argv)
    if a.selftest:
        result = selftest()
    elif a.verify:
        try:
            result = verify(a.verify)
        except (OSError, ValueError, KeyError) as e:
            result = {"status": "fail", "error": f"unreadable lock: {e}"}
    elif a.lock and a.file:
        result = lock(a.file, a.lock, a.write)
    elif not a.file:
        result = {"status": "fail", "error": "at least one --file is required"}
    else:
        result = run(a.file)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 1 if result["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
