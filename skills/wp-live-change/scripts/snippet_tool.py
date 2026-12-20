#!/usr/bin/env python3
"""snippet_tool (wp-live-change): content signatures, line patches and PHP name clashes for live snippets.

Subcommands (read-only; nothing is sent anywhere):
  hash     sha256 / sha1 / hash32 of a file or stdin after normalization (CRLF -> LF, trailing blanks,
           optional leading `<?php` strip as WPCode stores PHP snippets without it)
  patch    line patch from the live copy (base) to the repo copy (new): small JSON ops to apply in a
           browser editor, plus the expected sha256 after applying
  apply    apply a patch JSON to a base file locally and check the expected hash (dry rehearsal)
  clashes  global PHP function/class names defined in more than one snippet file (fatal in WPCode)

hash32 is DJB2-xor over code points of LF-joined, right-stripped lines - a cheap widget identity
for Elementor data, matching the JS `charCodeAt` loop for BMP text.

  python snippet_tool.py hash --file src/wpcode/global_override.php --strip-php-open --json
  python snippet_tool.py patch --base live.php --new repo.php --json
  python snippet_tool.py clashes src/wpcode/*.php --json
  python snippet_tool.py --selftest --json
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import sys
from pathlib import Path

FUNC_RX = re.compile(r"^\s*(?:final\s+|abstract\s+)?(function|class|interface|trait)\s+&?\s*([A-Za-z_]\w*)", re.M)


def normalize(text: str, strip_php_open: bool = False) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if text.startswith("\ufeff"):
        text = text[1:]
    if strip_php_open:
        text = re.sub(r"\A\s*<\?php[ \t]*\n?", "", text)
    return "\n".join(line.rstrip(" \t") for line in text.rstrip("\n").split("\n"))


def hash32(text: str) -> str:
    value = 5381
    for ch in text:
        value = ((value * 33) ^ ord(ch)) & 0xFFFFFFFF
    return format(value, "x")


def digests(text: str) -> dict:
    raw = text.encode("utf-8")
    return {"sha256": hashlib.sha256(raw).hexdigest(), "sha1": hashlib.sha1(raw).hexdigest(),
            "hash32": hash32(text), "lines": text.count("\n") + 1 if text else 0, "bytes": len(raw)}


def make_patch(base: str, new: str) -> list[dict]:
    a, b = base.split("\n"), new.split("\n")
    ops = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag != "equal":
            ops.append({"op": tag, "start": i1, "end": i2, "lines": b[j1:j2]})
    return ops


def apply_patch(base: str, ops: list[dict]) -> str:
    lines = base.split("\n")
    for op in sorted(ops, key=lambda o: o["start"], reverse=True):
        lines[op["start"]:op["end"]] = op["lines"]
    return "\n".join(lines)


def clashes(files: list[Path]) -> dict:
    seen: dict[str, list[str]] = {}
    for f in files:
        text = f.read_text(encoding="utf-8", errors="replace")
        depth_free = [m for m in FUNC_RX.finditer(text)]
        for m in depth_free:
            key = f"{m[1]} {m[2].lower()}"
            seen.setdefault(key, []).append(f.name)
    dup = {k: v for k, v in seen.items() if len(v) > 1}
    return {"status": "fail" if dup else "pass", "files": [str(f) for f in files], "defined": len(seen), "clashes": dup}


def read(path: str | None, strip: bool) -> str:
    text = sys.stdin.read() if path in (None, "-") else Path(path).read_text(encoding="utf-8", errors="replace")
    return normalize(text, strip)


def selftest() -> dict:
    fails = []
    if hash32("\n".join(["Gżira şehir — test"])) != "e638d8cf":
        fails.append("hash32 cross-check vector")
    if normalize("<?php\r\nfoo();  \r\n\r\n", True) != "foo();":
        fails.append("normalize")
    base, new = "a\nb\nc\nd", "a\nB\nc\nd\ne"
    ops = make_patch(base, new)
    if apply_patch(base, ops) != new or len(ops) != 2:
        fails.append("patch round trip")
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        p1, p2 = Path(t, "one.php"), Path(t, "two.php")
        p1.write_text("<?php\nfunction pv_a() {}\nfunction pv_b() {}\n", encoding="utf-8")
        p2.write_text("<?php\nfunction PV_A() {}\nclass Pv_Box {}\n", encoding="utf-8")
        res = clashes([p1, p2])
        if res["status"] != "fail" or list(res["clashes"]) != ["function pv_a"]:
            fails.append("clashes")
    return {"status": "ok" if not fails else "fail", "selftest": "snippet_tool.py", "failures": fails}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("hash"); s.add_argument("--file"); s.add_argument("--strip-php-open", action="store_true")
    s = sub.add_parser("patch"); s.add_argument("--base", required=True); s.add_argument("--new", required=True)
    s.add_argument("--strip-php-open", action="store_true")
    s = sub.add_parser("apply"); s.add_argument("--base", required=True); s.add_argument("--patch", required=True)
    s.add_argument("--strip-php-open", action="store_true")
    s = sub.add_parser("clashes"); s.add_argument("files", nargs="+", type=Path)
    for sp in sub.choices.values():
        sp.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.selftest:
            res = selftest()
        elif a.cmd == "hash":
            res = {"status": "ok", **digests(read(a.file, a.strip_php_open))}
        elif a.cmd == "patch":
            base, new = read(a.base, a.strip_php_open), read(a.new, a.strip_php_open)
            ops = make_patch(base, new)
            res = {"status": "ok", "base": digests(base)["sha256"], "expected": digests(new)["sha256"],
                   "ops": ops, "changed_lines": sum(max(o["end"] - o["start"], len(o["lines"])) for o in ops)}
        elif a.cmd == "apply":
            data = json.loads(Path(a.patch).read_text(encoding="utf-8"))
            base = read(a.base, a.strip_php_open)
            if digests(base)["sha256"] != data.get("base"):
                res = {"status": "fail", "error": "base hash differs from the patch base; re-read the live copy"}
            else:
                got = digests(apply_patch(base, data["ops"]))["sha256"]
                res = {"status": "ok" if got == data.get("expected") else "fail", "result": got, "expected": data.get("expected")}
        elif a.cmd == "clashes":
            res = clashes(a.files)
        else:
            res = {"status": "ok", "subcommands": sorted(sub.choices)}
    except (OSError, ValueError, KeyError) as e:
        res = {"status": "error", "error": f"{type(e).__name__}: {e}"}
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
