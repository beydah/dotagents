#!/usr/bin/env python3
"""wp_surface (wp-live-change): anonymous, read-only map of a live WordPress site before a change.

One GET of /wp-json/ (namespaces -> which plugins expose REST), one GET of the page with a cache
buster (cache headers, optimizer fingerprints, script-order risk) and an optional GraphQL probe.
No credentials are sent. Requests are serial with a pause and a browser-like User-Agent, because
some host WAFs reject script user agents; a 403/406/429 stops the run.

Status: pass | needs_review (REST index closed, optimizer risk found) | fail (site unreachable, WAF stop).

  python wp_surface.py --site https://example.com --json
  python wp_surface.py --site https://example.com --page /contact/ --graphql --json
  python wp_surface.py --selftest --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"
WAF_STOP = {403, 406, 429}
KNOWN_NS = {"litespeed": "LiteSpeed Cache", "elementor": "Elementor", "wpcode": "WPCode", "yoast": "Yoast SEO",
            "acf": "ACF", "wpgraphql": "WPGraphQL", "contact-form-7": "Contact Form 7", "wc": "WooCommerce"}
CACHE_HEADERS = ("x-litespeed-cache", "x-litespeed-cache-control", "x-cache", "x-gws-cache", "cf-cache-status",
                 "cache-control", "age", "vary")


class WafStop(Exception):
    pass


def get(url: str, timeout: float, data: bytes | None = None, ctype: str | None = None) -> tuple[int | None, dict, str]:
    headers = {"User-Agent": UA, "Accept": "text/html,application/json;q=0.9,*/*;q=0.8"}
    if ctype:
        headers["Content-Type"] = ctype
    req = urllib.request.Request(url, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read(2_000_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in WAF_STOP:
            raise WafStop(f"HTTP {e.code} on {url}")
        return e.code, {k.lower(): v for k, v in e.headers.items()}, ""
    except (urllib.error.URLError, OSError, ValueError) as e:
        return None, {}, str(getattr(e, "reason", e))[:200]


def namespaces(body: str) -> list[str]:
    try:
        return sorted(json.loads(body).get("namespaces", []))
    except (ValueError, AttributeError):
        return []


def plugins_from(ns: list[str]) -> list[str]:
    return sorted({label for key, label in KNOWN_NS.items() if any(n.split("/")[0].startswith(key) for n in ns)})


def html_signals(html: str) -> dict:
    combined = re.findall(r"/wp-content/litespeed/js/[0-9a-f]{16,}\.js", html)
    return {
        "litespeed_combined_js": len(set(combined)),
        "litespeed_combined_css": len(set(re.findall(r"/wp-content/litespeed/css/[0-9a-f]{16,}\.css", html))),
        "litespeed_deferred_scripts": html.count('type="litespeed/javascript"'),
        "lazyload_marks": html.count("data-lazyloaded"),
        "elementor": "elementor-kit-" in html or "elementor-frontend" in html,
        "wpcode_marks": html.count("wpcode"),
        "script_order_risk": len(set(combined)) > 0,
    }


def survey(site: str, page: str, graphql: bool, timeout: float, pause: float) -> dict:
    site = site.rstrip("/")
    out = {"site": site, "transport_hint": None}
    code, _, body = get(f"{site}/wp-json/", timeout)
    ns = namespaces(body) if code == 200 else []
    out["rest_index"] = {"http_status": code, "namespaces": ns, "plugins": plugins_from(ns)}
    time.sleep(pause)
    code, headers, html = get(f"{site}{page}{'&' if '?' in page else '?'}nc={int(time.time())}", timeout)
    out["page"] = {"url": f"{site}{page}", "http_status": code,
                   "cache": {h: headers[h] for h in CACHE_HEADERS if h in headers}, "signals": html_signals(html) if code == 200 else {}}
    if graphql:
        time.sleep(pause)
        code, _, body = get(f"{site}/graphql", timeout, json.dumps({"query": "{__typename}"}).encode(), "application/json")
        out["graphql"] = {"http_status": code, "ok": code == 200 and "__typename" in body}
    review = []
    if out["page"]["http_status"] != 200:
        status = "fail"
    else:
        status = "pass"
        if out["rest_index"]["http_status"] != 200:
            review.append("REST index not public: check the transport ladder before planning a REST write")
        if out["page"]["signals"].get("script_order_risk"):
            review.append("optimizer combines JS: script-order errors are likely after changes; prefer plugin settings over per-file excludes")
        status = "needs_review" if review else "pass"
    out["transport_hint"] = "rest" if out["rest_index"]["http_status"] == 200 else "browser-session"
    out["review"] = review
    out["status"] = status
    return out


def selftest() -> dict:
    fails = []
    ns = namespaces('{"namespaces": ["wp/v2", "litespeed/v1", "elementor/v1", "wpgraphql/v1"]}')
    if plugins_from(ns) != ["Elementor", "LiteSpeed Cache", "WPGraphQL"]:
        fails.append(f"plugins_from {plugins_from(ns)}")
    sig = html_signals('<script src="/wp-content/litespeed/js/0123456789abcdef0123.js"></script>'
                       '<div class="elementor-kit-5"></div><script type="litespeed/javascript"></script>')
    if not (sig["script_order_risk"] and sig["elementor"] and sig["litespeed_deferred_scripts"] == 1):
        fails.append("html_signals")
    if namespaces("not json") != []:
        fails.append("namespaces bad input")
    return {"status": "ok" if not fails else "fail", "selftest": "wp_surface.py", "failures": fails}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", help="site origin, e.g. https://example.com")
    ap.add_argument("--page", default="/", help="path to inspect (default /)")
    ap.add_argument("--graphql", action="store_true", help="also probe POST /graphql anonymously")
    ap.add_argument("--timeout", type=float, default=20)
    ap.add_argument("--pause", type=float, default=1.0, help="seconds between requests (>= 1 recommended)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = selftest()
    elif not a.site:
        res = {"status": "error", "error": "--site required"}
    else:
        try:
            res = survey(a.site, a.page if a.page.startswith("/") else "/" + a.page, a.graphql, a.timeout, max(a.pause, 0.0))
        except WafStop as e:
            res = {"status": "fail", "error": f"WAF stop: {e}; do not retry, tell the user"}
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res["status"] in ("ok", "pass", "needs_review") else 1


if __name__ == "__main__":
    sys.exit(main())
