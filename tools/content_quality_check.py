#!/usr/bin/env python3
"""Heuristic content quality gate for Markdown / HTML / text files (writer-judge loops). Read-only.

Scores five dimensions 0-100 (the content-loop gate is >= 80 each) and lists concrete findings:
  SEO      single H1, no skipped heading levels, 300+ words, keyword in H1 / first 100 words,
           keyword density 0.3-2.5 percent
  GEO      answer-first intro (first paragraph <= 60 words), lists or tables, concrete numbers,
           named sources (links)
  AEO      question headings, a short direct answer (<= 60 words) after each, FAQ section
  FISHING  hook/CTR: first heading 30-65 chars, a number or power word, short first sentence
  TRUST    no leaks (placeholders, lorem ipsum, TODO, template braces, AI-boilerplate), external
           source links, few exclamation marks, no duplicated sentences
Also reports word count, Flesch reading ease (English heuristic) and average sentence length.

Leaks are always a fail. Below `--min-score` on any dimension is a warn (fail with `--strict`).
`--keyword` enables the keyword checks. Status: pass | warn | fail.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from html import unescape
from pathlib import Path

LEAKS = [
    ("placeholder", re.compile(r"\b(lorem ipsum|TODO|TBD|FIXME|XXX)\b|\[(?:insert|placeholder|todo)[^\]]*\]", re.I)),
    ("template-braces", re.compile(r"\{\{[^}]*\}\}|\{%[^%]*%\}|<%[^%]*%>")),
    ("ai-boilerplate", re.compile(r"\b(as an ai language model|i cannot assist|here is the (?:article|content)|certainly! here)\b", re.I)),
    ("internal-note", re.compile(r"\b(draft only|do not publish|internal note)\b", re.I)),
]
POWER = re.compile(r"\b(\d+|guide|proven|complete|ultimate|best|free|easy|fast|simple|essential|mistakes|checklist|how to|why|what)\b", re.I)


def strip_front_matter(text: str) -> str:
    return re.sub(r"\A---\r?\n.*?\r?\n---\r?\n", "", text, count=1, flags=re.S)


def to_blocks(text: str, is_html: bool) -> dict:
    """Return headings [(level, text)], paragraphs [str], links [url], plain text."""
    text = strip_front_matter(text)
    headings, paragraphs, links = [], [], []
    if is_html:
        text = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", text)
        links = re.findall(r'(?i)<a\b[^>]*href=["\']([^"\']+)["\']', text)
        for m in re.finditer(r"(?is)<h([1-6])\b[^>]*>(.*?)</h\1>", text):
            headings.append((int(m.group(1)), " ".join(unescape(re.sub(r"<[^>]+>", " ", m.group(2))).split())))
        for m in re.finditer(r"(?is)<p\b[^>]*>(.*?)</p>", text):
            p = " ".join(unescape(re.sub(r"<[^>]+>", " ", m.group(1))).split())
            if p:
                paragraphs.append(p)
        lists = len(re.findall(r"(?i)<(ul|ol|table)\b", text))
        plain = " ".join(unescape(re.sub(r"<[^>]+>", " ", text)).split())
        order = [(m.start(), "h") for m in re.finditer(r"(?i)<h[1-6]\b", text)]
    else:
        text = re.sub(r"(?s)```.*?```", " ", text)
        links = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r"<(https?://[^>]+)>", text)
        buf: list[str] = []
        for line in text.splitlines():
            h = re.match(r"^(#{1,6})\s+(.*?)\s*#*$", line)
            if h:
                if buf:
                    paragraphs.append(" ".join(buf))
                    buf = []
                headings.append((len(h.group(1)), h.group(2).strip()))
            elif not line.strip():
                if buf:
                    paragraphs.append(" ".join(buf))
                    buf = []
            elif not re.match(r"^\s*([-*+]|\d+\.)\s", line) and not line.lstrip().startswith(("|", ">")):
                buf.append(line.strip())
        if buf:
            paragraphs.append(" ".join(buf))
        lists = len(re.findall(r"(?m)^\s*([-*+]|\d+\.)\s+\S", text)) + len(re.findall(r"(?m)^\|.*\|\s*$", text))
        plain = " ".join(re.sub(r"[#*_`>|]", " ", re.sub(r"\]\([^)]*\)", "]", text)).split())
    return {"headings": headings, "paragraphs": paragraphs, "links": links, "lists": lists, "plain": plain}


def syllables(word: str) -> int:
    w = re.sub(r"[^a-z]", "", word.lower())
    if not w:
        return 0
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and not w.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(n, 1)


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if len(s.split()) >= 2]


def clamp(v: float) -> int:
    return int(max(0, min(100, round(v))))


def evaluate(text: str, is_html: bool = False, keyword: str | None = None) -> dict:
    b = to_blocks(text, is_html)
    words = re.findall(r"[A-Za-z0-9'À-ɏ-]+", b["plain"])
    wc = len(words)
    sents = sentences(" ".join(b["paragraphs"]) or b["plain"])
    avg_sent = wc / max(len(sents), 1)
    syl = sum(syllables(w) for w in words)
    flesch = 206.835 - 1.015 * avg_sent - 84.6 * (syl / max(wc, 1)) if wc else 0.0
    h1s = [h for lvl, h in b["headings"] if lvl == 1]
    first_h = b["headings"][0][1] if b["headings"] else ""
    findings: list[str] = []
    leaks = []
    for name, rx in LEAKS:
        for m in rx.finditer(b["plain"]):
            leaks.append({"type": name, "text": m.group(0)[:40]})
    kw = keyword.lower().strip() if keyword else None
    kw_count = len(re.findall(re.escape(kw), b["plain"].lower())) if kw else 0
    density = 100 * kw_count * max(len(kw.split()), 1) / max(wc, 1) if kw else 0.0

    seo = 100
    if len(h1s) != 1:
        seo -= 25; findings.append(f"expected exactly one H1, found {len(h1s)}")
    levels = [lvl for lvl, _ in b["headings"]]
    if any(b2 - a2 > 1 for a2, b2 in zip(levels, levels[1:])):
        seo -= 15; findings.append("heading levels are skipped")
    if wc < 300:
        seo -= 25; findings.append(f"only {wc} words (300+ recommended)")
    if kw:
        if kw not in (h1s[0].lower() if h1s else ""):
            seo -= 15; findings.append("keyword missing from H1")
        if kw not in " ".join(words[:100]).lower():
            seo -= 10; findings.append("keyword missing from the first 100 words")
        if not 0.3 <= density <= 2.5:
            seo -= 15; findings.append(f"keyword density {density:.2f} percent outside 0.3-2.5")
    first_p = b["paragraphs"][0] if b["paragraphs"] else ""
    geo = 100
    if len(first_p.split()) > 60 or not first_p:
        geo -= 25; findings.append("intro paragraph missing or longer than 60 words")
    if not b["lists"]:
        geo -= 25; findings.append("no list or table for scannable facts")
    if not re.search(r"\d", b["plain"]):
        geo -= 20; findings.append("no concrete numbers")
    if not b["links"]:
        geo -= 20; findings.append("no linked sources")
    q_heads = [i for i, (lvl, h) in enumerate(b["headings"]) if h.endswith("?") or re.match(r"(?i)(what|why|how|when|where|who|which|can|do|does|is|are|should)\b", h)]
    faq = any(re.search(r"(?i)\b(faq|frequently asked|questions)\b", h) for _, h in b["headings"])
    aeo = 100
    if not q_heads:
        aeo -= 45; findings.append("no question-style headings")
    if not faq:
        aeo -= 25; findings.append("no FAQ section")
    if q_heads and b["paragraphs"] and any(len(p.split()) > 60 for p in b["paragraphs"][:3]):
        aeo -= 15; findings.append("early paragraphs exceed 60 words; answers should be short")
    if not b["paragraphs"]:
        aeo -= 15
    fishing = 100
    if not 30 <= len(first_h) <= 65:
        fishing -= 30; findings.append(f"title/H1 length {len(first_h)} outside 30-65")
    if not POWER.search(first_h):
        fishing -= 25; findings.append("title has no number or power word")
    if first_p and len(first_p.split(". ")[0].split()) > 25:
        fishing -= 20; findings.append("first sentence longer than 25 words")
    trust = 100
    if leaks:
        trust -= min(60, 30 * len(leaks))
    if not any(l.startswith("http") for l in b["links"]):
        trust -= 20; findings.append("no external source link")
    if b["plain"].count("!") > 3:
        trust -= 15; findings.append("too many exclamation marks")
    dupes = {s.lower() for s in sents if sents.count(s) > 1}
    if dupes:
        trust -= 15; findings.append("duplicated sentences")
    for lk in leaks:
        findings.append(f"leak: {lk['type']} ({lk['text']})")
    return {"words": wc, "flesch": round(flesch, 1), "avg_sentence_words": round(avg_sent, 1),
            "keyword_density": round(density, 2) if kw else None,
            "scores": {"SEO": clamp(seo), "GEO": clamp(geo), "AEO": clamp(aeo), "FISHING": clamp(fishing), "TRUST": clamp(trust)},
            "leaks": leaks, "findings": findings}


def collect(paths: list[Path]) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        if p.is_dir():
            out += sorted(f for f in p.rglob("*") if f.suffix.lower() in (".md", ".markdown", ".html", ".htm", ".txt"))
        elif p.is_file():
            out.append(p)
    return out


def run(paths: list[Path], keyword: str | None, min_score: int, strict: bool) -> dict:
    files = collect(paths)
    results = []
    for f in files:
        r = evaluate(f.read_text(encoding="utf-8", errors="replace"), f.suffix.lower() in (".html", ".htm"), keyword)
        low = [k for k, v in r["scores"].items() if v < min_score]
        r.update(file=str(f), below_threshold=low,
                 status="fail" if r["leaks"] or (strict and low) else "warn" if low else "pass")
        results.append(r)
    if not results:
        return {"status": "fail", "checked": 0, "results": [], "issues": ["no content files found"]}
    order = {"pass": 0, "warn": 1, "fail": 2}
    worst = max((r["status"] for r in results), key=order.get)
    return {"status": worst, "checked": len(results), "min_score": min_score, "results": results, "issues": []}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", type=Path, help="content files or directories")
    ap.add_argument("--keyword", help="primary keyword / phrase")
    ap.add_argument("--min-score", type=int, default=80)
    ap.add_argument("--strict", action="store_true", help="scores below --min-score fail")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    res = run(a.paths, a.keyword, a.min_score, a.strict)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"status: {res['status']} ({res['checked']} files)")
        for r in res["results"]:
            print(f"  {r['file']}: {r['status']} {r['scores']}")
            for f in r["findings"]:
                print(f"    - {f}")
    return 1 if res["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
