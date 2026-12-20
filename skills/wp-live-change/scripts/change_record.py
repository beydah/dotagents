#!/usr/bin/env python3
"""change_record (wp-live-change): the before-copy and the changelog line of a live WordPress change.

Subcommands (read-only unless --write):
  backup  save the current state of the target before writing: a REST resource (GET, optional
          ?context=edit with an application password read from env vars) or a file you copied from
          an editor (--from-file). Output: <out>/<YYYY-MM-DD>/<label>.<ext> + sha256 in the JSON.
  log     build one changelog line (date, target, channel, change, before -> after, evidence, rollback)
          and, with --write, append it to a Markdown changelog under a heading.

Secrets: only env var names are passed; values are never printed or written. Backups go to the
skill's outputs/backups/ (git-ignored) unless --out points elsewhere; never commit them if they hold PII.

  python change_record.py backup --url "https://example.com/wp-json/wp/v2/pages/12?context=edit" \
      --auth-env WP_USERNAME:WP_APPLICATION_PASSWORD --label page-12 --write --json
  python change_record.py backup --from-file live-snippet.php --label snippet-global --write --json
  python change_record.py log --target "WPCode global_style" --channel browser-editor --change "..." \
      --before <sha> --after <sha> --evidence "anonymous GET ok" --rollback "paste backup ..." \
      --file docs/CHANGELOG.md --write --json
  python change_record.py --selftest --json
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
DEFAULT_OUT = Path(__file__).resolve().parent.parent / "outputs" / "backups"


def safe_label(s: str) -> str:
    return re.sub(r"[^a-z0-9._-]+", "-", s.lower()).strip("-") or "backup"


def auth_header(spec: str | None) -> tuple[dict, dict]:
    if not spec:
        return {}, {"auth": "anonymous"}
    user_var, _, pass_var = spec.partition(":")
    user, pw = os.environ.get(user_var), os.environ.get(pass_var)
    info = {"auth": "app-password", user_var: bool(user), pass_var: bool(pw)}
    if not (user and pw):
        return {}, info | {"auth": "missing"}
    token = base64.b64encode(f"{user}:{pw}".encode()).decode()
    return {"Authorization": f"Basic {token}"}, info


def fetch(url: str, headers: dict, timeout: float) -> tuple[int | None, bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"} | headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        return e.code, b"", ""
    except (urllib.error.URLError, OSError, ValueError) as e:
        return None, str(getattr(e, "reason", e)).encode()[:200], ""


def cmd_backup(a) -> dict:
    day = dt.date.today().isoformat()
    label = safe_label(a.label)
    if a.from_file:
        data = Path(a.from_file).read_bytes()
        ext, source, info = Path(a.from_file).suffix or ".txt", str(a.from_file), {"auth": "n/a"}
    else:
        if not a.url:
            return {"status": "error", "error": "--url or --from-file required"}
        headers, info = auth_header(a.auth_env)
        if info["auth"] == "missing":
            return {"status": "error", "error": "auth env vars not set", **info}
        code, data, ctype = fetch(a.url, headers, a.timeout)
        if code != 200:
            return {"status": "fail", "http_status": code, "error": data.decode("utf-8", "replace") or "non-200",
                    "transport_reason": "backup read failed; do not write without a before-copy", **info}
        ext, source = (".json" if "json" in ctype else ".html"), a.url
    dest = Path(a.out) / day / f"{label}{ext}"
    res = {"status": "ok", "source": source, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
           "path": str(dest), "written": False, **info}
    if a.write:
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists() and not a.overwrite:
            return res | {"status": "fail", "error": "backup exists; pass a new --label or --overwrite"}
        dest.write_bytes(data)
        res["written"] = True
    return res


def log_line(a) -> str:
    parts = [a.date or dt.date.today().isoformat(), a.target, a.channel, a.change,
             f"{a.before or '-'} -> {a.after or '-'}", a.evidence, f"rollback: {a.rollback}"]
    return "- " + " | ".join(p.replace("\n", " ").strip() for p in parts)


def cmd_log(a) -> dict:
    line = log_line(a)
    res = {"status": "ok", "line": line, "written": False}
    if a.write:
        if not a.file:
            return {"status": "error", "error": "--file required with --write"}
        p = Path(a.file)
        text = p.read_text(encoding="utf-8") if p.exists() else ""
        heading = f"## {a.heading}"
        if heading in text:
            text = text.replace(heading, f"{heading}\n\n{line}", 1)
        else:
            text = text.rstrip("\n") + (f"\n\n{heading}\n\n{line}\n" if text else f"{heading}\n\n{line}\n")
        p.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
        res |= {"written": True, "file": str(p)}
    return res


def selftest() -> dict:
    import tempfile
    fails = []
    if safe_label("Page 12 / Home") != "page-12-home":
        fails.append("safe_label")
    os.environ.pop("ZZ_U", None)
    if auth_header("ZZ_U:ZZ_P")[1]["auth"] != "missing" or auth_header(None)[1]["auth"] != "anonymous":
        fails.append("auth_header")
    ns = argparse.Namespace(date="2026-01-02", target="T", channel="rest", change="c", before="a", after="b",
                            evidence="e", rollback="r", file=None, write=False, heading="Live changes")
    if log_line(ns) != "- 2026-01-02 | T | rest | c | a -> b | e | rollback: r":
        fails.append("log_line")
    with tempfile.TemporaryDirectory() as t:
        src = Path(t, "live.php"); src.write_text("x", encoding="utf-8")
        b = cmd_backup(argparse.Namespace(from_file=str(src), url=None, label="snip", out=t, write=True,
                                          overwrite=False, auth_env=None, timeout=5))
        if not (b["written"] and Path(b["path"]).read_text() == "x"):
            fails.append("backup from file")
        log = Path(t, "CHANGELOG.md"); log.write_text("# Log\n\n## Live changes\n\n- old\n", encoding="utf-8")
        ns.file, ns.write = str(log), True
        cmd_log(ns)
        if log.read_text(encoding="utf-8").index("rollback: r") > log.read_text(encoding="utf-8").index("- old"):
            fails.append("log newest first")
    return {"status": "ok" if not fails else "fail", "selftest": "change_record.py", "failures": fails}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("backup"); s.add_argument("--url"); s.add_argument("--from-file")
    s.add_argument("--auth-env", help="USER_VAR:PASS_VAR env var names for an application password")
    s.add_argument("--label", required=True); s.add_argument("--out", default=str(DEFAULT_OUT))
    s.add_argument("--timeout", type=float, default=30); s.add_argument("--overwrite", action="store_true")
    s = sub.add_parser("log")
    for f in ("target", "channel", "change", "evidence", "rollback"):
        s.add_argument(f"--{f}", required=True)
    s.add_argument("--before"); s.add_argument("--after"); s.add_argument("--date")
    s.add_argument("--file"); s.add_argument("--heading", default="Live changes")
    for sp in sub.choices.values():
        sp.add_argument("--write", action="store_true"); sp.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.selftest:
            res = selftest()
        elif a.cmd == "backup":
            res = cmd_backup(a)
        elif a.cmd == "log":
            res = cmd_log(a)
        else:
            res = {"status": "ok", "subcommands": sorted(sub.choices)}
    except OSError as e:
        res = {"status": "error", "error": f"{type(e).__name__}: {e}"}
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
