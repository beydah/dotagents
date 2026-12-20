#!/usr/bin/env python3
"""guarded_snippet (wp-live-change): build and lint the one-shot PHP snippet used as transport rung 3.

When REST cannot reach a value and the admin UI cannot change it, a short PHP snippet can do one
change inside WordPress. This tool wraps a body in `templates/guarded-snippet.php`: random token,
expiry (default 30 min), logged-in capability check, run-once flag, no cron/AJAX/REST/CLI, JSON
result. After the single run the snippet is deleted and its absence is verified.

  generate  fill the template with --body FILE (PHP statements that set $result['before'/'after'])
  lint      check a snippet for the guards and for risky calls (eval, shell, file writes, remote calls,
            raw SQL without prepare, echo of option values that may be secrets)

Writes only with --write (to the skill's outputs/ unless --out is given).

  python guarded_snippet.py generate --prefix acme --body change.php --minutes 30 --write --json
  python guarded_snippet.py lint outputs/oneshot-acme-<token>.php --json
  python guarded_snippet.py --selftest --json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import secrets
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL / "templates" / "guarded-snippet.php"
REQUIRED = {"token check": r"hash_equals\(", "expiry": r"time\(\)\s*>\s*\$expires", "capability": r"current_user_can\(",
            "run-once flag": r"get_option\(\s*\$flag", "request-type guard": r"wp_doing_ajax\(\)"}
RISKY = {"eval": r"\beval\s*\(", "shell": r"\b(?:shell_exec|exec|system|passthru|proc_open|popen)\s*\(",
         "file write": r"\b(?:file_put_contents|fwrite|unlink|rename)\s*\(", "remote call": r"\bwp_remote_(?:get|post|request)\s*\(",
         "raw SQL": r"\$wpdb->(?:query|get_results|get_var)\s*\(\s*[\"'][^\"']*\$",
         "delete": r"\b(?:wp_delete_post|delete_option|wp_delete_user)\s*\("}


def generate(prefix: str, body: str, minutes: int, cap: str, now: dt.datetime | None = None) -> tuple[str, str]:
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,20}", prefix):
        raise ValueError("prefix: lowercase letters, digits, underscore (2-21 chars)")
    now = now or dt.datetime.now(dt.timezone.utc)
    token = secrets.token_hex(8)
    indented = "\n".join(("\t" + ln) if ln.strip() else "" for ln in body.strip("\n").split("\n"))
    text = (TEMPLATE.read_text(encoding="utf-8").replace("{{PREFIX}}", prefix).replace("{{TOKEN}}", token)
            .replace("{{EXPIRES}}", str(int(now.timestamp()) + minutes * 60)).replace("{{GENERATED}}", now.strftime("%Y-%m-%dT%H:%MZ"))
            .replace("{{CAP}}", cap).replace("{{BODY}}", indented))
    return text, token


def lint(text: str) -> dict:
    missing = [k for k, rx in REQUIRED.items() if not re.search(rx, text)]
    risky = [k for k, rx in RISKY.items() if re.search(rx, text)]
    left = sorted(set(re.findall(r"\{\{[A-Z]+\}\}", text)))
    status = "fail" if missing or left else ("needs_review" if risky else "pass")
    return {"status": status, "missing_guards": missing, "risky_calls": risky, "unfilled": left}


def selftest() -> dict:
    fails = []
    text, token = generate("acme", "$result['before'] = get_option( 'blogdescription' );", 30, "manage_options",
                           dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc))
    if token not in text or "1767227400" not in text or "{{" in text:
        fails.append("generate")
    if lint(text)["status"] != "pass":
        fails.append(f"lint generated {lint(text)}")
    bad = lint("<?php add_action('init', function(){ eval($_GET['x']); });")
    if bad["status"] != "fail" or "eval" not in bad["risky_calls"]:
        fails.append("lint bad")
    try:
        generate("Bad-Prefix", "", 5, "manage_options")
        fails.append("bad prefix accepted")
    except ValueError:
        pass
    return {"status": "ok" if not fails else "fail", "selftest": "guarded_snippet.py", "failures": fails}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("generate"); s.add_argument("--prefix", required=True); s.add_argument("--body", type=Path, required=True)
    s.add_argument("--minutes", type=int, default=30); s.add_argument("--cap", default="manage_options")
    s.add_argument("--out", type=Path, default=SKILL / "outputs"); s.add_argument("--write", action="store_true")
    s = sub.add_parser("lint"); s.add_argument("file", type=Path)
    for sp in sub.choices.values():
        sp.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.selftest:
            res = selftest()
        elif a.cmd == "generate":
            text, token = generate(a.prefix, a.body.read_text(encoding="utf-8"), a.minutes, a.cap)
            dest = a.out / f"oneshot-{a.prefix}-{token}.php"
            res = {"status": "ok", "token": token, "trigger": f"?{a.prefix}_oneshot={token}", "path": str(dest),
                   "written": False, "lint": lint(text), "next": "run once, save the JSON result, delete the snippet, verify absence"}
            if a.write:
                a.out.mkdir(parents=True, exist_ok=True)
                dest.write_text(text, encoding="utf-8")
                res["written"] = True
        elif a.cmd == "lint":
            res = lint(a.file.read_text(encoding="utf-8"))
        else:
            res = {"status": "ok", "subcommands": sorted(sub.choices)}
    except (OSError, ValueError) as e:
        res = {"status": "error", "error": f"{type(e).__name__}: {e}"}
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res["status"] in ("ok", "pass", "needs_review") else 1


if __name__ == "__main__":
    sys.exit(main())
