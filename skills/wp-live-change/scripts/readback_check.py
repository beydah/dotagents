#!/usr/bin/env python3
"""readback_check (wp-live-change): verify a live change from an independent, anonymous channel.

Fetches each URL without cookies and with a cache buster (desktop and, with --mobile, a phone UA),
then checks:
  --expect TEXT   must appear (repeatable; `TEXT=N` requires exactly N occurrences)
  --absent TEXT   must not appear (e.g. a removed snippet's signature or a one-shot token)
  --assets        every same-origin CSS/JS asset the page links returns 200 (catches the purge-order
                  trap where cached HTML points at optimizer files that no longer exist)
Requests are serial with a pause; a 403/406/429 stops the run (WAF), it is not retried.

Status: pass | fail (expectation missed, asset 404, page not 200) | error.

  python readback_check.py --url https://example.com/ --expect 'id="promo-banner"' --assets --json
  python readback_check.py --url https://example.com/a/ --url https://example.com/b/ --absent "oneshot-7f3a" --mobile --json
  python readback_check.py --selftest --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UAS = {"desktop": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36",
       "mobile": "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Mobile Safari/537.36"}
WAF_STOP = {403, 406, 429}
ASSET_RX = re.compile(r"""(?:href|src)=["']([^"']+\.(?:css|js)(?:\?[^"']*)?)["']""", re.I)


class WafStop(Exception):
    pass


def bust(url: str) -> str:
    return url + ("&" if "?" in url else "?") + f"rb={int(time.time() * 1000)}"


def get(url: str, ua: str, timeout: float, head: bool = False) -> tuple[int | None, dict, str]:
    req = urllib.request.Request(url, method="HEAD" if head else "GET",
                                 headers={"User-Agent": ua, "Accept": "text/html,*/*;q=0.8", "Cache-Control": "no-cache"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, "" if head else r.read(3_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in WAF_STOP:
            raise WafStop(f"HTTP {e.code} on {url}")
        return e.code, {}, ""
    except (urllib.error.URLError, OSError, ValueError) as e:
        return None, {}, str(getattr(e, "reason", e))[:200]


def parse_expect(items: list[str]) -> list[tuple[str, int | None]]:
    out = []
    for it in items:
        m = re.fullmatch(r"(.+)=(\d+)", it, re.S)
        out.append((m[1], int(m[2])) if m else (it, None))
    return out


def text_checks(html: str, expect, absent) -> list[dict]:
    rows = []
    for text, n in expect:
        c = html.count(text)
        rows.append({"check": "expect", "text": text, "count": c, "want": n if n is not None else ">=1",
                     "pass": c == n if n is not None else c >= 1})
    for text in absent:
        c = html.count(text)
        rows.append({"check": "absent", "text": text, "count": c, "want": 0, "pass": c == 0})
    return rows


def same_origin_assets(html: str, page_url: str) -> list[str]:
    host = urllib.parse.urlsplit(page_url).netloc
    seen = []
    for ref in ASSET_RX.findall(html):
        full = urllib.parse.urljoin(page_url, ref.replace("&amp;", "&"))
        if urllib.parse.urlsplit(full).netloc == host and full not in seen:
            seen.append(full)
    return seen


def check(urls, expect, absent, assets, mobile, timeout, pause, max_assets) -> dict:
    results, ok = [], True
    for url in urls:
        for dev in (["desktop", "mobile"] if mobile else ["desktop"]):
            code, headers, html = get(bust(url), UAS[dev], timeout)
            row = {"url": url, "device": dev, "http_status": code,
                   "cache": {k: headers[k] for k in ("x-litespeed-cache", "x-cache", "cf-cache-status", "age") if k in headers}}
            row["checks"] = text_checks(html, expect, absent) if code == 200 else []
            if assets and code == 200:
                broken = []
                for a in same_origin_assets(html, url)[:max_assets]:
                    time.sleep(pause / 4)
                    st, _, _ = get(a, UAS[dev], timeout, head=True)
                    if st != 200:
                        broken.append({"asset": a, "http_status": st})
                row["broken_assets"] = broken
            row["pass"] = code == 200 and all(c["pass"] for c in row["checks"]) and not row.get("broken_assets")
            ok &= row["pass"]
            results.append(row)
            time.sleep(pause)
    return {"status": "pass" if ok else "fail", "results": results}


def selftest() -> dict:
    fails = []
    html = ('<link href="/wp-content/litespeed/css/abc.css?ver=1" rel="stylesheet"><script src="https://cdn.other.net/x.js">'
            '</script><script src="https://example.com/wp-includes/js/a.js"></script><div id="promo"></div><div id="promo"></div>')
    if same_origin_assets(html, "https://example.com/p/") != ["https://example.com/wp-content/litespeed/css/abc.css?ver=1",
                                                            "https://example.com/wp-includes/js/a.js"]:
        fails.append("same_origin_assets")
    rows = text_checks(html, parse_expect(['id="promo"=2', "missing"]), ["oneshot"])
    if [r["pass"] for r in rows] != [True, False, True]:
        fails.append("text_checks")
    if not bust("https://e.com/?a=1").startswith("https://e.com/?a=1&rb="):
        fails.append("bust")
    return {"status": "ok" if not fails else "fail", "selftest": "readback_check.py", "failures": fails}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", action="append", default=[])
    ap.add_argument("--expect", action="append", default=[])
    ap.add_argument("--absent", action="append", default=[])
    ap.add_argument("--assets", action="store_true")
    ap.add_argument("--max-assets", type=int, default=60)
    ap.add_argument("--mobile", action="store_true", help="also fetch with a phone user agent")
    ap.add_argument("--timeout", type=float, default=25)
    ap.add_argument("--pause", type=float, default=1.0)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = selftest()
    elif not a.url:
        res = {"status": "error", "error": "--url required"}
    else:
        try:
            res = check(a.url, parse_expect(a.expect), a.absent, a.assets, a.mobile, a.timeout, a.pause, a.max_assets)
        except WafStop as e:
            res = {"status": "fail", "error": f"WAF stop: {e}; do not retry, tell the user"}
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
