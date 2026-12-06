#!/usr/bin/env python3
"""Draft up to 5 evidence-backed tasks for tomorrow from repo state.

Sources, in order: open `- [ ]` items in TASKS.md files, TODO/FIXME markers in
files changed or untracked in git, and dirty-tree leftovers. Each task carries
its evidence (file:line). Fewer than 5 is fine; nothing is invented. Output is
a suggestion only; --write FILE saves it as Markdown.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

MARK = re.compile(r"\b(TODO|FIXME)\b[:\s]*(.*)")


def add_args(p):
    p.add_argument("--root", default=".")
    p.add_argument("--write", metavar="FILE")


def collect(root):
    tasks = []
    for tf in sorted(glob.glob(os.path.join(root, "**", "TASKS.md"), recursive=True)):
        if ".git" in tf or "node_modules" in tf:
            continue
        with open(tf, encoding="utf-8", errors="replace") as fh:
            for no, line in enumerate(fh, 1):
                if line.strip().startswith("- [ ]"):
                    tasks.append({"what": line.strip()[5:].strip(),
                                  "evidence": f"{os.path.relpath(tf, root).replace(chr(92), '/')}:{no}"})
    out = subprocess.run(["git", "-C", root, "status", "--porcelain"], capture_output=True, text=True)
    for line in out.stdout.splitlines() if out.returncode == 0 else []:
        rel = line[3:].strip().strip('"')
        path = os.path.join(root, rel)
        if not os.path.isfile(path) or rel.endswith("TASKS.md"):
            continue
        try:
            with open(path, encoding="utf-8") as fh:
                for no, text in enumerate(fh, 1):
                    m = MARK.search(text)
                    if m:
                        tasks.append({"what": (m.group(2) or "resolve marker").strip()[:100],
                                      "evidence": f"{rel}:{no}"})
        except (OSError, UnicodeDecodeError):
            continue
    return tasks[:5]


def run(a):
    tasks = collect(a.root)
    md = "# Tasks for tomorrow\n\n" + "\n".join(
        f"{i}. {t['what']} (evidence: `{t['evidence']}`)" for i, t in enumerate(tasks, 1)) + "\n"
    if a.write:
        with open(a.write, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(md)
    return {"status": "ok" if tasks else "warn", "count": len(tasks), "tasks": tasks}


def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "init", "-q", tmp], check=True)
        with open(os.path.join(tmp, "TASKS.md"), "w", encoding="utf-8") as fh:
            fh.write("- [x] done\n- [ ] ship docs\n")
        with open(os.path.join(tmp, "code.py"), "w", encoding="utf-8") as fh:
            fh.write("x = 1\n# TODO: handle errors\n")
        tasks = collect(tmp)
    okay = len(tasks) == 2 and tasks[0]["what"] == "ship docs" and tasks[1]["evidence"] == "code.py:2"
    return {"status": "ok" if okay else "fail", "check": "TASKS item + TODO marker"}


def _emit(res, as_json):
    if as_json:
        print(json.dumps(res, indent=2, ensure_ascii=True))
    else:
        for key, val in res.items():
            print(f"{key}: {val}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument("--json", action="store_true", help="emit JSON")
    parser.add_argument("--selftest", action="store_true",
                        help="run an offline self-check in a temp dir")
    add_args(parser)
    args = parser.parse_args(argv)
    res = selftest() if args.selftest else run(args)
    _emit(res, args.json or args.selftest)
    return 1 if res.get("status") == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
