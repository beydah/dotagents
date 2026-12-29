#!/usr/bin/env python3
"""Validate an XML sitemap or sitemap index.

Counts entries, detects duplicates, non-absolute or non-http(s) locations,
malformed lastmod dates, mixed hosts and the 50,000-URL limit. With --probe N
the first N page URLs are requested with HEAD (network, explicit opt-in).
With --thin N, N random pages of every site section are downloaded one by one
and the words left after removing the shared template are counted, so sections
full of empty or near-empty pages show up (network, explicit opt-in).
The network is otherwise used only when the source is an http(s) URL. Read-only.

Usage:
  python sitemap_check.py --source https://example.com/sitemap.xml --json
  python sitemap_check.py --source sitemap.xml --json
  python sitemap_check.py --source sitemap.xml --thin 5 [--delay 1.1] [--user-agent UA] --json
  python sitemap_check.py --selftest --json
"""
import argparse
import json
import random
import re
import statistics
import sys
import tempfile
import time
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

UA = "search-audit-script/1.0"
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}([T ][\d:.]+(Z|[+-]\d{2}:?\d{2})?)?$")


def load(source, timeout=15):
    if source.lower().startswith(("http://", "https://")):
        req = urllib.request.Request(source, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    return Path(source).read_bytes()


def local(tag):
    return tag.rsplit("}", 1)[-1]


def analyze(data):
    root = ET.fromstring(data)
    kind = local(root.tag)
    if kind not in ("urlset", "sitemapindex"):
        return {"status": "fail", "error": f"unexpected root element: {kind}"}
    locs, bad_dates = [], []
    for node in root:
        loc = lastmod = None
        for ch in node:
            if local(ch.tag) == "loc":
                loc = (ch.text or "").strip()
            elif local(ch.tag) == "lastmod":
                lastmod = (ch.text or "").strip()
        if loc:
            locs.append(loc)
            if lastmod and not DATE.match(lastmod):
                bad_dates.append(loc)
    dupes = sorted({u for u in locs if locs.count(u) > 1})
    bad_loc = [u for u in locs if urlparse(u).scheme not in ("http", "https") or not urlparse(u).netloc]
    hosts = sorted({urlparse(u).netloc for u in locs if urlparse(u).netloc})
    issues = []
    if not locs:
        issues.append("empty")
    if len(locs) > 50000:
        issues.append("over_50000_entries")
    if dupes:
        issues.append("duplicate_urls")
    if bad_loc:
        issues.append("invalid_locations")
    if bad_dates:
        issues.append("bad_lastmod_format")
    if len(hosts) > 1:
        issues.append("multiple_hosts")
    status = "fail" if ("empty" in issues or "invalid_locations" in issues) else ("warn" if issues else "ok")
    return {"status": status, "type": kind, "entries": len(locs), "hosts": hosts,
            "duplicates": dupes[:20], "invalid_locations": bad_loc[:20],
            "bad_lastmod": bad_dates[:20], "issues": issues, "sample": locs[:5], "_locs": locs}


def probe(urls, timeout=10):
    out = []
    for u in urls:
        try:
            req = urllib.request.Request(u, method="HEAD", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                out.append({"url": u, "code": r.status})
        except Exception as e:
            out.append({"url": u, "error": type(e).__name__, "code": getattr(e, "code", None)})
    return out


class Lines(HTMLParser):
    """Visible text, one entry per block element."""
    HIDDEN = {"script", "style", "noscript", "svg", "option", "template"}
    INLINE = {"b", "strong", "i", "em", "u", "span", "a", "small", "sup", "sub", "font"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth, self.out = 0, []

    def handle_starttag(self, tag, attrs):
        self.depth += tag in self.HIDDEN
        if tag not in self.INLINE:
            self.out.append("\n")

    def handle_endtag(self, tag):
        self.depth = max(0, self.depth - (tag in self.HIDDEN))
        if tag not in self.INLINE:
            self.out.append("\n")

    def handle_data(self, data):
        if not self.depth:
            self.out.append(data)


def page_lines(html):
    parser = Lines()
    parser.feed(html)
    return [x for x in (re.sub(r"\s+", " ", t).strip() for t in "".join(parser.out).split("\n")) if x]


def thin(pages, limit=100):
    """pages: [(section, url, html)]. Lines present on 60%+ of all pages are template."""
    parsed = [(sec, url, page_lines(html)) for sec, url, html in pages]
    seen = Counter(line for _, _, lines in parsed for line in set(lines))
    template = {line for line, n in seen.items() if len(parsed) >= 5 and n >= 0.6 * len(parsed)}
    sections = {}
    for sec, url, lines in parsed:
        words = sum(len(re.findall(r"\w+", x)) for x in lines if x not in template)
        sections.setdefault(sec, []).append((words, url))
    rows = [{"section": sec, "sampled": len(v), "median_own_words": round(statistics.median(w for w, _ in v)),
             "thin": sum(w < limit for w, _ in v), "thin_urls": [u for w, u in v if w < limit][:10]}
            for sec, v in sections.items()]
    return sorted(rows, key=lambda r: -r["thin"] / r["sampled"])


def sample_sections(locs, n, seed=0):
    groups = {}
    for u in locs:
        parts = [x for x in urlparse(u).path.split("/") if x]
        if len(parts) > 1:  # section fronts are lists, not content pages
            groups.setdefault(parts[0], []).append(u)
    rng = random.Random(seed)
    return [(sec, u) for sec, v in groups.items() for u in rng.sample(v, min(n, len(v)))]


def fetch_pages(picked, delay, timeout, agent):
    pages, errors = [], []
    for sec, u in picked:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": agent})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                pages.append((sec, u, r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")))
        except Exception as e:
            errors.append({"url": u, "error": type(e).__name__, "code": getattr(e, "code", None)})
            if getattr(e, "code", None) in (403, 406, 429):
                break  # the server asks us to stop
        time.sleep(delay)
    return pages, errors


SAMPLE = b"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>https://example.com/</loc><lastmod>2026-01-01</lastmod></url>
<url><loc>https://example.com/about</loc><lastmod>2026-01-02T10:00:00Z</lastmod></url>
</urlset>"""


def selftest():
    res = analyze(SAMPLE)
    assert res["status"] == "ok" and res["entries"] == 2, res
    dup = SAMPLE.replace(b"/about", b"/")
    assert "duplicate_urls" in analyze(dup)["issues"]
    assert analyze(b'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"></sitemapindex>')["status"] == "fail"
    menu = "<ul><li>Home</li><li>Contact</li></ul>"
    full = "<p>" + "useful words " * 80 + "</p>"
    pages = [("guide", f"/guide/{i}", f"{menu}<h1>City {i}</h1>") for i in range(3)]
    pages += [("news", f"/news/{i}", f"{menu}<h1>Item {i}</h1>{full}<p>note {i}</p>") for i in range(3)]
    rows = thin(pages)
    assert rows[0]["section"] == "guide" and rows[0]["thin"] == 3, rows
    assert rows[1]["thin"] == 0 and rows[1]["median_own_words"] > 100, rows
    assert len(sample_sections([f"https://a.test/x/{i}" for i in range(9)] + ["https://a.test/x"], 4)) == 4
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "sitemap.xml"
        f.write_bytes(SAMPLE)
        assert analyze(load(str(f)))["entries"] == 2
    return {"status": "ok", "selftest": "sitemap_check"}


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows pipes default to the ANSI code page
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--source", help="sitemap URL or local XML file")
    p.add_argument("--probe", type=int, default=0, metavar="N", help="HEAD-request the first N URLs")
    p.add_argument("--thin", type=int, default=0, metavar="N", help="download N random pages per section and count own words")
    p.add_argument("--thin-words", type=int, default=100, help="a page with fewer own words is thin (default 100)")
    p.add_argument("--delay", type=float, default=1.1, help="seconds between page downloads")
    p.add_argument("--user-agent", default=UA)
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
            result = analyze(load(a.source, a.timeout))
            locs = result.pop("_locs", [])
            result["source"] = a.source
            if a.probe and locs:
                result["probe"] = probe(locs[:a.probe])
                if any(x.get("code") != 200 for x in result["probe"]) and result["status"] == "ok":
                    result["status"] = "warn"
            if a.thin and locs:
                pages, errors = fetch_pages(sample_sections(locs, a.thin), a.delay, a.timeout, a.user_agent)
                result["thin_sections"], result["thin_errors"] = thin(pages, a.thin_words), errors[:20]
                if (errors or any(r["thin"] for r in result["thin_sections"])) and result["status"] == "ok":
                    result["status"] = "warn"
        except Exception as e:
            result = {"status": "fail", "error": f"{type(e).__name__}: {e}"}
    result.pop("_locs", None)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 1 if result["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
