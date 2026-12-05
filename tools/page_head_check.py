#!/usr/bin/env python3
"""Page head / on-page SEO audit with JSON-LD diagnosis, for local HTML files or URLs.

Per page it extracts and checks: <title> (10-65 chars), meta description (50-165 chars), canonical
(present, absolute, same host as the page URL), robots noindex, <html lang>, viewport, exactly one
<h1>, title/H1 overlap, Open Graph title/description/image, and every JSON-LD block.

JSON-LD diagnosis codes per block: ok, cdata (CDATA wrapper added by an editor; auto-fix hint
`strip-cdata`), html (HTML tags inside), entities (&quot; etc.), smart-quotes, trailing-comma,
invalid. Parsed blocks are checked for required properties of common types (Article, FAQPage,
Organization, Product, BreadcrumbList, WebSite, LocalBusiness, Person).

Inputs: positional paths or URLs. URLs are fetched one at a time with a delay (`--delay`) and a
browser-like User-Agent; a 403/406/429 stops the run. Read-only. No network for local files.
Status: pass | warn | fail (a fail-level problem on any page).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

UA = "Mozilla/5.0 (compatible; agents-page-head-check/1.0)"
BLOCK = {403, 406, 429}
REQUIRED = {
    "Article": ["headline"], "BlogPosting": ["headline"], "NewsArticle": ["headline"],
    "FAQPage": ["mainEntity"], "Organization": ["name"], "LocalBusiness": ["name"],
    "Product": ["name"], "BreadcrumbList": ["itemListElement"], "WebSite": ["name"], "Person": ["name"],
}
_CDATA = re.compile(r"^\s*(?://\s*)?<!\[CDATA\[|(?://\s*)?\]\]>\s*$", re.M)


class _Head(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.h1s, self.metas, self.links, self.ld = "", [], [], [], []
        self.lang = None
        self._in = None
        self._buf: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "meta":
            self.metas.append(a)
        elif tag == "link":
            self.links.append(a)
        elif tag == "title" and not self.title:
            self._in, self._buf = "title", []
        elif tag == "h1":
            self._in, self._buf = "h1", []
        elif tag == "script" and a.get("type", "").lower() == "application/ld+json":
            self._in, self._buf = "ld", []

    def handle_data(self, data):
        if self._in:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if self._in == "title" and tag == "title":
            self.title = " ".join("".join(self._buf).split())
        elif self._in == "h1" and tag == "h1":
            self.h1s.append(" ".join("".join(self._buf).split()))
        elif self._in == "ld" and tag == "script":
            self.ld.append("".join(self._buf))
        else:
            return
        self._in = None


def types_of(obj) -> list[str]:
    out: list[str] = []

    def walk(o):
        if isinstance(o, dict):
            t = o.get("@type")
            out.extend([t] if isinstance(t, str) else [str(x) for x in t] if isinstance(t, list) else [])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(obj)
    return sorted(set(out))


def missing_props(obj) -> list[str]:
    miss: list[str] = []

    def walk(o):
        if isinstance(o, dict):
            t = o.get("@type")
            for typ in ([t] if isinstance(t, str) else t if isinstance(t, list) else []):
                for prop in REQUIRED.get(typ, []):
                    if not o.get(prop):
                        miss.append(f"{typ}.{prop}")
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(obj)
    return miss


def diagnose_jsonld(block: str) -> dict:
    block = block.strip()
    try:
        data = json.loads(block)
        res = {"issue": "ok", "types": types_of(data)}
        miss = missing_props(data)
        if miss:
            res["missing"] = miss
        return res
    except json.JSONDecodeError as e:
        err = f"{e.msg} (line {e.lineno}, col {e.colno})"
    if "<![CDATA[" in block:
        res = {"issue": "cdata", "error": err}
        try:
            res["types"] = types_of(json.loads(_CDATA.sub("", block)))
            res["fix"] = "strip-cdata"
        except json.JSONDecodeError:
            pass
        return res
    if re.search(r"<\s*/?\s*(p|br|span|div|strong|em|b|i|a)\b", block, re.I):
        return {"issue": "html", "error": err}
    if re.search(r"&(quot|nbsp|amp|#\d+);", block):
        return {"issue": "entities", "error": err, "fix": "unescape"}
    if re.search("[“”‘’]", block):
        return {"issue": "smart-quotes", "error": err}
    if re.search(r",\s*[}\]]", block):
        return {"issue": "trailing-comma", "error": err, "fix": "remove-comma"}
    return {"issue": "invalid", "error": err}


def analyze(html: str, url: str | None = None) -> dict:
    p = _Head()
    p.feed(html)
    meta = {}
    for m in p.metas:
        key = (m.get("name") or m.get("property") or "").lower()
        if key and "content" in m:
            meta.setdefault(key, m["content"].strip())
    canon = next((l.get("href", "") for l in p.links if "canonical" in l.get("rel", "").lower().split()), "")
    problems: list[dict] = []

    def add(level, msg):
        problems.append({"level": level, "message": msg})

    t = p.title
    if not t:
        add("fail", "missing <title>")
    elif not 10 <= len(t) <= 65:
        add("warn", f"title length {len(t)} outside 10-65")
    d = meta.get("description", "")
    if not d:
        add("warn", "missing meta description")
    elif not 50 <= len(d) <= 165:
        add("warn", f"meta description length {len(d)} outside 50-165")
    if not canon:
        add("warn", "missing canonical link")
    else:
        if not urlparse(canon).netloc:
            add("warn", "canonical is not absolute")
        elif url and urlparse(url).netloc and urlparse(url).netloc.lower() != urlparse(canon).netloc.lower():
            add("warn", "canonical points to another host")
    if "noindex" in meta.get("robots", "").lower():
        add("warn", "robots noindex")
    if not p.lang:
        add("warn", "missing <html lang>")
    if "viewport" not in meta:
        add("warn", "missing viewport meta")
    if len(p.h1s) != 1:
        add("fail" if not p.h1s else "warn", f"{len(p.h1s)} <h1> elements (expected 1)")
    elif t:
        words = {w for w in re.findall(r"\w{4,}", p.h1s[0].lower())}
        if words and not words & set(re.findall(r"\w{4,}", t.lower())):
            add("warn", "title and h1 share no meaningful word")
    for k in ("og:title", "og:description", "og:image"):
        if k not in meta:
            add("warn", f"missing {k}")
    ld = [diagnose_jsonld(b) for b in p.ld]
    for i, b in enumerate(ld, 1):
        if b["issue"] != "ok":
            add("fail", f"JSON-LD block {i}: {b['issue']}")
        elif b.get("missing"):
            add("warn", f"JSON-LD block {i} missing {', '.join(b['missing'])}")
    return {"url": url, "title": t, "description": d, "h1": p.h1s, "canonical": canon, "lang": p.lang,
            "jsonld": ld, "problems": problems}


def fetch(url: str, timeout: int) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(2_000_000).decode(r.headers.get_content_charset() or "utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except (urllib.error.URLError, OSError):
        return 0, ""


def run(targets: list[str], delay: float = 2.0, timeout: int = 20) -> dict:
    pages, stopped = [], None
    for i, tgt in enumerate(targets):
        if re.match(r"https?://", tgt):
            if i and delay:
                time.sleep(delay)
            code, html = fetch(tgt, timeout)
            if code in BLOCK:
                stopped = f"blocked with HTTP {code} at {tgt}"
                break
            if code != 200:
                pages.append({"url": tgt, "http": code, "problems": [{"level": "fail", "message": f"HTTP {code or 'error'}"}]})
                continue
            page = analyze(html, tgt)
            page["http"] = code
        else:
            path = Path(tgt)
            if not path.is_file():
                pages.append({"url": tgt, "problems": [{"level": "fail", "message": "file not found"}]})
                continue
            page = analyze(path.read_text(encoding="utf-8", errors="replace"), None)
            page["url"] = tgt
        pages.append(page)
    fails = sum(1 for pg in pages for pr in pg["problems"] if pr["level"] == "fail")
    warns = sum(1 for pg in pages for pr in pg["problems"] if pr["level"] == "warn")
    status = "fail" if fails or stopped else "warn" if warns else "pass"
    return {"status": status, "checked": len(pages), "stopped": stopped, "pages": pages,
            "summary": {"fail": fails, "warn": warns}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("targets", nargs="+", help="HTML file paths or http(s) URLs")
    ap.add_argument("--delay", type=float, default=2.0, help="seconds between URL fetches")
    ap.add_argument("--timeout", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res = run(a.targets, a.delay, a.timeout)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"status: {res['status']} ({res['checked']} pages)")
        for pg in res["pages"]:
            print(f"  {pg['url']}")
            for pr in pg["problems"]:
                print(f"    [{pr['level']}] {pr['message']}")
    return 1 if res["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
