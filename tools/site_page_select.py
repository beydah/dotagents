#!/usr/bin/env python3
"""Select a representative set of major pages from a sitemap (for site audits and check-ups).

Input: a sitemap.xml / sitemap index given as a local file or an http(s) URL (child sitemaps of
an index are followed, up to `--max-sitemaps`), or a plain text file of URLs (`--urls-file`).
Selection (`--limit N`, default 25):
  1. the home page first;
  2. then pages ranked by path depth (shallow first), `lastmod` (newer first) and sitemap
     priority, picked round-robin across the first path segments so every section is represented;
  3. noise is excluded: feeds, wp-json, admin/login, tag/author/date archives, pagination,
     attachments, query strings, non-HTML assets. Add more with `--exclude REGEX` (repeatable).
Output lists each selected URL with its section, depth and the reason it was picked, plus the
number of candidates and excluded URLs. Read-only; the network is used only for URL inputs.
Status: pass | warn (fewer pages than requested) | fail (nothing parsed / fetch error).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

UA = "Mozilla/5.0 (compatible; agents-site-page-select/1.0)"
NOISE = re.compile(r"(?i)(/feed/?$|/wp-json|/wp-admin|/wp-login|/login|/admin|/cart|/checkout|/tag/|/author/|/category/.+/page/|"
                   r"/page/\d+|/\d{4}/\d{2}(/|$)|/attachment/|\.(xml|jpg|jpeg|png|gif|webp|svg|pdf|zip|css|js|json|txt)$)")


def strip_ns(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def read_source(src: str, timeout: int = 20) -> str:
    if re.match(r"https?://", src):
        req = urllib.request.Request(src, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    return Path(src).read_text(encoding="utf-8", errors="replace")


def parse_sitemap(xml_text: str) -> tuple[list[dict], list[str]]:
    """Return (url entries, child sitemap locations)."""
    root = ET.fromstring(xml_text.encode("utf-8"))
    entries, children = [], []
    for node in root:
        kind = strip_ns(node.tag)
        data = {strip_ns(c.tag): (c.text or "").strip() for c in node}
        if kind == "sitemap" and data.get("loc"):
            children.append(data["loc"])
        elif kind == "url" and data.get("loc"):
            try:
                prio = float(data.get("priority", "0.5"))
            except ValueError:
                prio = 0.5
            entries.append({"url": data["loc"], "lastmod": data.get("lastmod", ""), "priority": prio})
    return entries, children


def load_entries(source: str, max_sitemaps: int = 20) -> list[dict]:
    entries: list[dict] = []
    queue, seen = [source], set()
    while queue and len(seen) < max_sitemaps:
        cur = queue.pop(0)
        if cur in seen:
            continue
        seen.add(cur)
        found, children = parse_sitemap(read_source(cur))
        entries += found
        queue.extend(children)
    return entries


def section_of(url: str) -> str:
    parts = [p for p in urlparse(url).path.split("/") if p]
    return parts[0] if len(parts) > 1 else ("(home)" if not parts else "(top)")


def depth_of(url: str) -> int:
    return len([p for p in urlparse(url).path.split("/") if p])


def select(entries: list[dict], limit: int = 25, exclude: list[str] | None = None) -> dict:
    extra = [re.compile(x) for x in (exclude or [])]
    seen, candidates, excluded = set(), [], []
    for e in entries:
        u = e["url"].split("#")[0]
        key = u.rstrip("/").lower()
        if key in seen:
            continue
        seen.add(key)
        if urlparse(u).query or NOISE.search(urlparse(u).path) or any(x.search(u) for x in extra):
            excluded.append(u)
            continue
        candidates.append({**e, "url": u, "depth": depth_of(u), "section": section_of(u)})
    candidates.sort(key=lambda c: (c["depth"], -_lm(c["lastmod"]), -c["priority"], c["url"]))
    selected: list[dict] = []
    home = [c for c in candidates if c["depth"] == 0]
    for c in home[:1]:
        selected.append({**c, "reason": "home page"})
    rest = [c for c in candidates if c not in home[:1]]
    buckets: dict[str, list[dict]] = {}
    for c in rest:
        buckets.setdefault(c["section"], []).append(c)
    order = sorted(buckets, key=lambda s: (buckets[s][0]["depth"], s))
    while len(selected) < limit and any(buckets.values()):
        for s in order:
            if buckets[s] and len(selected) < limit:
                c = buckets[s].pop(0)
                selected.append({**c, "reason": f"section '{s}' depth {c['depth']}"})
    status = "fail" if not candidates else "warn" if len(selected) < limit else "pass"
    return {"status": status, "limit": limit, "candidates": len(candidates), "excluded": len(excluded),
            "selected": [{k: s[k] for k in ("url", "section", "depth", "lastmod", "reason")} for s in selected]}


def _lm(value: str) -> int:
    digits = re.sub(r"\D", "", value)[:8]
    return int(digits) if digits else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", nargs="?", help="sitemap.xml path or URL")
    ap.add_argument("--urls-file", type=Path, help="text file with one URL per line instead of a sitemap")
    ap.add_argument("--limit", type=int, default=25)
    ap.add_argument("--exclude", action="append", default=[], help="regex of URLs to drop (repeatable)")
    ap.add_argument("--max-sitemaps", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    if not a.source and not a.urls_file:
        ap.error("give a sitemap source or --urls-file")
    try:
        if a.urls_file:
            entries = [{"url": ln.strip(), "lastmod": "", "priority": 0.5}
                       for ln in a.urls_file.read_text(encoding="utf-8").splitlines() if ln.strip().startswith("http")]
        else:
            entries = load_entries(a.source, a.max_sitemaps)
    except (OSError, ET.ParseError, ValueError) as exc:
        res = {"status": "fail", "error": f"{type(exc).__name__}: {exc}", "selected": []}
    else:
        res = select(entries, a.limit, a.exclude)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"status: {res['status']}, selected {len(res['selected'])}")
        for s in res["selected"]:
            print(f"  {s['url']}  ({s['reason']})")
    return 1 if res["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
