#!/usr/bin/env python3
"""Append one dated entry to an append-only MEMORY.md.

Dry-run by default (prints the entry). With --write the entry is appended at
the end of the file; existing text is never rewritten. Refuses entries that
look like they contain secrets. The check mode (no --entry) verifies that the
dated headings in the file are in ascending order.
"""
import argparse
import datetime
import json
import os
import re
import sys
import tempfile

SECRET = re.compile(r"(?i)\b(api[_-]?key|token|password|secret)\s*[:=]\s*\S{8,}")
HEAD = re.compile(r"^## (\d{4}-\d{2}-\d{2})", re.M)


def add_args(p):
    p.add_argument("--file", default="MEMORY.md")
    p.add_argument("--entry", default="", help="entry text (markdown)")
    p.add_argument("--title", default="", help="short title after the date")
    p.add_argument("--date", default=datetime.date.today().isoformat())
    p.add_argument("--write", action="store_true", help="append to the file")


def read(path):
    if os.path.isfile(path):
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    return ""


def run(a):
    text = read(a.file)
    dates = HEAD.findall(text)
    ordered = dates == sorted(dates)
    if not a.entry:
        return {"status": "ok" if ordered else "warn", "entries": len(dates), "ordered": ordered}
    if SECRET.search(a.entry):
        return {"status": "fail", "error": "entry looks like it contains a secret"}
    heading = f"## {a.date}" + (f" - {a.title}" if a.title else "")
    block = f"\n{heading}\n{a.entry.strip()}\n"
    if a.write:
        with open(a.file, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(block if text.endswith("\n") or not text else "\n" + block)
    return {"status": "ok", "entry": block, "written": bool(a.write)}


def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "MEMORY.md")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("# Memory\n\n## 2026-01-01\nold entry\n")
        res = run(argparse.Namespace(file=path, entry="new fact", title="t", date="2026-01-02",
                                     write=True))
        text = read(path)
        bad = run(argparse.Namespace(file=path, entry="token = abcdefghijkl", title="",
                                     date="2026-01-03", write=True))
        chk = run(argparse.Namespace(file=path, entry="", title="", date="", write=False))
    okay = res["written"] and text.startswith("# Memory\n\n## 2026-01-01\nold entry\n") \
        and "new fact" in text and bad["status"] == "fail" and chk["entries"] == 2
    return {"status": "ok" if okay else "fail", "check": "append-only, secret refusal, order"}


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
