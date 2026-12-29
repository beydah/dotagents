#!/usr/bin/env python3
"""Extract and sanity-check JSON-LD structured data from a page.

Finds every application/ld+json block, parses it (including @graph), lists the
@type values and flags invalid JSON, missing @context and missing recommended
properties for Organization, Article, Product, BreadcrumbList and FAQPage.
With --visible it also compares the markup with what a reader sees: the same
page-level type printed twice, FAQ questions or answers that are not on the
page, and a dateModified that differs from the visible "updated" date.
The network is used only when the source is an http(s) URL. Read-only.

Usage:
  python jsonld_extract.py --source https://example.com/ --json
  python jsonld_extract.py --source page.html --json
  python jsonld_extract.py --source page.html --visible --json
  python jsonld_extract.py --selftest --json
"""
import argparse
import html as html_lib
import json
import re
import sys
import tempfile
import urllib.request
from pathlib import Path

UA = "search-audit-script/1.0"
BLOCK = re.compile(r"<script[^>]+type=[\"']application/ld\+json[\"'][^>]*>(.*?)</script>", re.I | re.S)
RECOMMENDED = {
    "Organization": ["name", "url", "logo"],
    "Article": ["headline", "datePublished", "author", "image"],
    "NewsArticle": ["headline", "datePublished", "author", "image"],
    "BlogPosting": ["headline", "datePublished", "author", "image"],
    "Product": ["name", "image", "offers"],
    "BreadcrumbList": ["itemListElement"],
    "FAQPage": ["mainEntity"],
}


# types a page may describe only once; a second copy usually comes from a plugin or the page body
ONCE = ("FAQPage", "Article", "NewsArticle", "BlogPosting", "BreadcrumbList", "Product")
MONTHS = {name: i % 12 + 1 for i, name in enumerate(
    ("january february march april may june july august september october november december "
     "ocak \u015fubat mart nisan may\u0131s haziran temmuz a\u011fustos eyl\u00fcl ekim kas\u0131m aral\u0131k").split())}
UPDATED = re.compile(r"(?:last updated|updated on|updated|son g\u00fcncelleme|g\u00fcncelleme)\s*:?\s*"
                     r"(\d{4}-\d{2}-\d{2}|\d{1,2}[ .]\w+[ .]\d{4}|\w+ \d{1,2}, \d{4})", re.I)


def load(source, timeout=15):
    if source.lower().startswith(("http://", "https://")):
        req = urllib.request.Request(source, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode(r.headers.get_content_charset() or "utf-8", "replace")
    return Path(source).read_text(encoding="utf-8", errors="replace")


def flatten(data):
    if isinstance(data, list):
        for x in data:
            yield from flatten(x)
    elif isinstance(data, dict):
        if "@graph" in data:
            yield from flatten(data["@graph"])
        else:
            yield data


def analyze(html):
    blocks = BLOCK.findall(html)
    entities, errors, warnings = [], [], []
    for i, raw in enumerate(blocks, 1):
        try:
            data = json.loads(raw.strip())
        except ValueError as e:
            errors.append({"block": i, "error": f"invalid JSON: {e}"})
            continue
        if isinstance(data, dict) and "@context" not in data and "@graph" not in data:
            warnings.append({"block": i, "warning": "missing @context"})
        for node in flatten(data):
            types = node.get("@type", [])
            types = [types] if isinstance(types, str) else list(types)
            for t in types:
                missing = [k for k in RECOMMENDED.get(t, []) if k not in node]
                entities.append({"block": i, "type": t, "missing_recommended": missing})
                if missing:
                    warnings.append({"block": i, "warning": f"{t} missing {', '.join(missing)}"})
    if errors:
        status = "fail"
    elif not blocks or warnings:
        status = "warn"
    else:
        status = "ok"
    return {"status": status, "blocks": len(blocks),
            "types": sorted({e["type"] for e in entities}),
            "entities": entities, "errors": errors, "warnings": warnings or
            ([{"warning": "no JSON-LD found"}] if not blocks else [])}


def plain(text):
    """Text as a reader sees it, reduced so typography never causes a false difference."""
    text = re.sub(r"<(script|style|template|noscript)\b[^>]*>.*?</\1>|<!--.*?-->", " ", text, flags=re.I | re.S)
    text = html_lib.unescape(html_lib.unescape(re.sub(r"<[^>]+>", " ", text)))
    return re.sub(r"[\W_]+", " ", text.replace("\u0130", "i").lower()).strip()


def iso_date(text):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        return m.group(0)
    parts = re.findall(r"\d+|[^\W\d_]+", text)
    if len(parts) != 3:
        return None
    if not parts[0].isdigit():
        parts = [parts[1], parts[0], parts[2]]
    month = int(parts[1]) if parts[1].isdigit() else MONTHS.get(parts[1].lower(), 0)
    return f"{int(parts[2]):04d}-{month:02d}-{int(parts[0]):02d}" if 1 <= month <= 12 else None


def visible_check(html):
    """Markup that does not match the page: duplicates, hidden FAQ text, two different update dates."""
    nodes, seen, out = [], {}, []
    for raw in BLOCK.findall(html):
        try:
            nodes += list(flatten(json.loads(raw.strip())))
        except ValueError:
            continue  # analyze() already reports broken JSON
    page = plain(html)
    body = html_lib.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<(script|style)\b[^>]*>.*?</\1>", " ", html, flags=re.I | re.S)))
    shown = {d for d in (iso_date(x) for x in UPDATED.findall(body)) if d}
    for node in nodes:
        types = node.get("@type", [])
        types = [types] if isinstance(types, str) else list(types)
        for t in types:
            seen[t] = seen.get(t, 0) + 1
        if "FAQPage" in types:
            questions = node.get("mainEntity") or []
            for q in [questions] if isinstance(questions, dict) else questions:
                answer = q.get("acceptedAnswer") or {}
                answer = answer[0] if isinstance(answer, list) and answer else answer
                for part, text in (("question", q.get("name")), ("answer", (answer or {}).get("text"))):
                    if text and plain(str(text)) not in page:
                        out.append({"issue": f"faq_{part}_not_visible", "text": str(text)[:120]})
        modified = str(node.get("dateModified") or "")[:10]
        if modified and shown and modified not in shown:
            out.append({"issue": "date_mismatch", "markup": modified, "visible": sorted(shown)})
    out += [{"issue": "duplicate_type", "type": t, "count": n} for t, n in seen.items() if t in ONCE and n > 1]
    return [x for i, x in enumerate(out) if x not in out[:i]]


SAMPLE = """<html><head><script type="application/ld+json">
{"@context":"https://schema.org","@type":"Organization","name":"Ex","url":"https://example.com","logo":"https://example.com/l.png"}
</script><script type="application/ld+json">
{"@context":"https://schema.org","@graph":[{"@type":"BreadcrumbList","itemListElement":[]}]}
</script></head></html>"""


def selftest():
    res = analyze(SAMPLE)
    assert res["status"] == "ok" and res["types"] == ["BreadcrumbList", "Organization"], res
    assert analyze('<script type="application/ld+json">{bad</script>')["status"] == "fail"
    assert analyze("<html></html>")["status"] == "warn"
    faq = '<script type="application/ld+json">{"@context":"https://schema.org","@type":"FAQPage","dateModified":"2026-05-02",' \
          '"mainEntity":[{"@type":"Question","name":"Is it open?","acceptedAnswer":{"@type":"Answer","text":"Yes, <b>daily</b>."}}]}</script>'
    page = "<h3>Is it open?</h3><p>Yes, daily.</p><p>Last updated: 2 May 2026</p>"
    assert visible_check(faq + page) == [], visible_check(faq + page)
    found = [x["issue"] for x in visible_check(faq + faq + "<h3>Is it open?</h3><p>Updated: 2026-05-01</p>")]
    assert found == ["faq_answer_not_visible", "date_mismatch", "duplicate_type"], found
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "p.html"
        f.write_text(SAMPLE, encoding="utf-8")
        assert analyze(load(str(f)))["blocks"] == 2
    return {"status": "ok", "selftest": "jsonld_extract"}


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows pipes default to the ANSI code page
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--source", help="http(s) URL or local HTML file")
    p.add_argument("--visible", action="store_true", help="compare the markup with the visible page")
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
            if a.visible:
                result["visible"] = visible_check(page)
                if result["visible"] and result["status"] == "ok":
                    result["status"] = "warn"
        except Exception as e:
            result = {"status": "fail", "error": f"{type(e).__name__}: {e}"}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 1 if result["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
