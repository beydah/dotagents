#!/usr/bin/env python3
"""Extract on-page SEO head signals from a URL or local HTML file.

Reports title, meta description, robots meta, canonical, html lang, hreflang
alternates, Open Graph tags, viewport and H1 count, with length and presence
checks. The network is used only when the source is an http(s) URL. Read-only.
With --baseline FILE (JSON saved from an earlier run) it reports what drifted:
a new noindex, a moved canonical, a changed title, H1 count or lost hreflang.
With --links it requests every link of the page once, one after another with a
pause: ok, redirected (with the final address), broken, or blocked. A host that
answers 403, 406 or 429 is asked nothing more: blocked means "not checked".

Usage:
  python fetch_head.py --source https://example.com/ --json
  python fetch_head.py --source page.html --json
  python fetch_head.py --source https://example.com/ --baseline before.json --json
  python fetch_head.py --source draft.html --links --base https://example.com/ --json
  python fetch_head.py --selftest --json
"""
import argparse
import json
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

UA = "search-audit-script/1.0"


def load(source, timeout=15):
    if source.lower().startswith(("http://", "https://")):
        req = urllib.request.Request(source, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")
    return Path(source).read_text(encoding="utf-8", errors="replace")


class Head(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = None
        self._in_title = False
        self.meta = {}
        self.og = {}
        self.canonical = None
        self.hreflang = []
        self.lang = None
        self.h1 = 0

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html":
            self.lang = a.get("lang")
        elif tag == "title" and self.title is None:
            self._in_title, self.title = True, ""
        elif tag == "meta":
            name = a.get("name", "").lower()
            prop = a.get("property", "").lower()
            if name:
                self.meta[name] = a.get("content", "")
            if prop.startswith("og:"):
                self.og[prop] = a.get("content", "")
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            if "canonical" in rel:
                self.canonical = a.get("href")
            if "alternate" in rel and a.get("hreflang"):
                self.hreflang.append({"hreflang": a["hreflang"], "href": a.get("href", "")})
        elif tag == "h1":
            self.h1 += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title and self.title is not None:
            self.title += data


def analyze(html):
    p = Head()
    p.feed(html)
    title = (p.title or "").strip()
    desc = p.meta.get("description", "").strip()
    issues = []
    if not title:
        issues.append(("fail", "missing_title"))
    elif len(title) > 60:
        issues.append(("warn", "title_over_60_chars"))
    if not desc:
        issues.append(("warn", "missing_meta_description"))
    elif len(desc) > 160:
        issues.append(("warn", "meta_description_over_160_chars"))
    if not p.canonical:
        issues.append(("warn", "missing_canonical"))
    if p.h1 != 1:
        issues.append(("warn", f"h1_count_{p.h1}"))
    if not p.lang:
        issues.append(("warn", "missing_html_lang"))
    if "viewport" not in p.meta:
        issues.append(("warn", "missing_viewport"))
    if "noindex" in p.meta.get("robots", "").lower():
        issues.append(("warn", "noindex_present"))
    codes = [c for _, c in issues]
    status = "fail" if any(s == "fail" for s, _ in issues) else ("warn" if issues else "ok")
    return {
        "status": status, "title": title, "title_length": len(title),
        "meta_description": desc, "meta_description_length": len(desc),
        "robots_meta": p.meta.get("robots"), "canonical": p.canonical,
        "lang": p.lang, "hreflang": p.hreflang, "open_graph": p.og,
        "h1_count": p.h1, "issues": codes,
    }


def drift(before, now):
    """Changes since the baseline, most harmful first."""
    out = []

    def add(severity, field, old, new):
        out.append({"severity": severity, "field": field, "before": old, "now": new})

    blocked = [("noindex" in (x.get("robots_meta") or "").lower()) for x in (before, now)]
    if blocked[0] != blocked[1]:
        add("critical" if blocked[1] else "info", "noindex", blocked[0], blocked[1])
    if before.get("canonical") != now.get("canonical"):
        add("critical" if before.get("canonical") else "info", "canonical", before.get("canonical"), now.get("canonical"))
    for field, severity in (("title", "warning"), ("h1_count", "warning"), ("lang", "warning"),
                            ("meta_description", "info")):
        if before.get(field) != now.get(field):
            add("critical" if field == "title" and not now.get(field) else severity, field, before.get(field), now.get(field))
    lost = {h["hreflang"] for h in before.get("hreflang") or []} - {h["hreflang"] for h in now.get("hreflang") or []}
    if lost:
        add("warning", "hreflang", sorted(lost), "missing")
    order = ("critical", "warning", "info")
    return sorted(out, key=lambda d: order.index(d["severity"]))


def page_links(html, base):
    """Unique http(s) links of the page body in reading order, without fragments."""
    html = re.sub(r"<(script|style|template)\b[^>]*>.*?</\1>|<!--.*?-->", " ", html, flags=re.I | re.S)
    out = []
    for m in re.finditer(r"<a\b[^>]*?\bhref=[\"']([^\"']+)[\"']", html, re.I):
        url = urljoin(base or "", m.group(1).replace("&amp;", "&").strip()).split("#")[0]
        if url.startswith(("http://", "https://")) and url not in out:
            out.append(url)
    return out


def probe(url, timeout=15):
    """Status and final address of one link; the body is not read."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
            return r.status, r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, url
    except (urllib.error.URLError, OSError, ValueError):
        return 0, url


def check_links(urls, ask=probe, pause=1.0, limit=60):
    """Serial check; stops asking a host after it refuses once."""
    rows, refused = [], set()
    for url in urls[:limit]:
        host = urlsplit(url).netloc.lower()
        if host in refused:
            rows.append({"url": url, "state": "blocked", "code": None})
            continue
        if rows and pause:
            time.sleep(pause)
        code, final = ask(url)
        if code in (403, 406, 429):
            refused.add(host)
            rows.append({"url": url, "state": "blocked", "code": code})
        elif code and code < 400:
            moved = final.split("#")[0] != url
            rows.append({"url": url, "state": "redirected" if moved else "ok", "code": code, **({"final": final} if moved else {})})
        else:
            rows.append({"url": url, "state": "broken" if code else "unreachable", "code": code or None})
    counts = {}
    for r in rows:
        counts[r["state"]] = counts.get(r["state"], 0) + 1
    status = "fail" if counts.get("broken") else ("warn" if set(counts) - {"ok"} or len(urls) > limit else "ok")
    return {"status": status, "counts": counts, "not_checked": max(0, len(urls) - limit),
            "problems": [r for r in rows if r["state"] != "ok"]}


SAMPLE = """<!doctype html><html lang="en"><head><title>Example page title</title>
<meta name="description" content="A short description."><meta name="viewport" content="width=device-width">
<link rel="canonical" href="https://example.com/"><link rel="alternate" hreflang="de" href="https://example.com/de/">
<meta property="og:title" content="Example"></head><body><h1>Hello</h1></body></html>"""


def selftest():
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "p.html"
        f.write_text(SAMPLE, encoding="utf-8")
        res = analyze(load(str(f)))
        assert res["status"] == "ok" and res["hreflang"][0]["hreflang"] == "de", res
        assert analyze("<html><body></body></html>")["status"] == "fail"
        assert drift(res, res) == []
        moved = analyze(SAMPLE.replace("example.com/\"><link", "example.com/other\"><link").replace(
            "<meta name=\"viewport\"", "<meta name=\"robots\" content=\"noindex\"><meta name=\"viewport\""))
        assert [d["field"] for d in drift(res, moved)] == ["noindex", "canonical"], drift(res, moved)
    urls = page_links('<a href="/a#x">1</a><a href="/a">2</a><a href="https://b.test/x">3</a><a href="https://b.test/y">4</a>'
                      '<a href="/old">5</a><a href="/gone">6</a><a href="mailto:a@b.test">7</a>', "https://a.test/")
    assert urls == ["https://a.test/a", "https://b.test/x", "https://b.test/y", "https://a.test/old", "https://a.test/gone"], urls
    asked = []

    def fake(url):
        asked.append(url)
        return {"https://b.test/x": (403, url), "https://a.test/old": (200, "https://a.test/new"),
                "https://a.test/gone": (404, url)}.get(url, (200, url))

    res = check_links(urls, fake, pause=0)
    assert res["status"] == "fail" and res["counts"] == {"ok": 1, "blocked": 2, "redirected": 1, "broken": 1}, res
    assert "https://b.test/y" not in asked, asked
    return {"status": "ok", "selftest": "fetch_head"}


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows pipes default to the ANSI code page
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--source", help="http(s) URL or local HTML file")
    p.add_argument("--baseline", help="JSON output of an earlier run to compare with")
    p.add_argument("--links", action="store_true", help="request every link of the page once")
    p.add_argument("--base", help="page address used to resolve relative links of a local file")
    p.add_argument("--pause", type=float, default=1.0, help="seconds between link requests")
    p.add_argument("--timeout", type=int, default=15)
    p.add_argument("--json", action="store_true")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args(argv)
    if a.selftest:
        result = selftest()
    elif not a.source:
        result = {"status": "fail", "error": "--source is required"}
    else:
        try:
            page = load(a.source, a.timeout)
            result = analyze(page)
            result["source"] = a.source
            if a.links:
                base = a.base or (a.source if a.source.lower().startswith("http") else "")
                result["links"] = check_links(page_links(page, base), lambda u: probe(u, a.timeout), max(a.pause, 0.5))
                if result["links"]["status"] == "fail":
                    result["status"] = "fail"
                elif result["links"]["status"] == "warn" and result["status"] == "ok":
                    result["status"] = "warn"
            if a.baseline:
                result["drift"] = drift(json.loads(Path(a.baseline).read_text(encoding="utf-8")), result)
                worst = {d["severity"] for d in result["drift"]}
                if "critical" in worst:
                    result["status"] = "fail"
                elif "warning" in worst and result["status"] == "ok":
                    result["status"] = "warn"
        except Exception as e:  # network or file errors
            result = {"status": "fail", "error": f"{type(e).__name__}: {e}"}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 1 if result["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
