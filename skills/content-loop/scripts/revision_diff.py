#!/usr/bin/env python3
"""Compare two versions of a content file for no-regression review.

Reports word-count delta, similarity ratio, headings added/removed, links
added/removed and a short unified diff. Status warn when similarity is very
low (a rewrite rather than a revision) or links/headings were dropped.
With --facts the files are read as source and draft: every number in the draft
must exist in the source, and a number must keep the condition it had there
("from", "per week", "excluding", an age limit).
With --claims FILE (JSON list) the draft is checked against its claim table:
every claim needs a source, an address, a reading date and a scope, no claim may
be unsupported or read too long ago, and every number in the draft must appear
in a claim. Read-only.

Usage:
  python revision_diff.py --old v1.md --new v2.md [--min-similarity 0.4] --json
  python revision_diff.py --old source.md official-page.txt --new draft.md --facts --json
  python revision_diff.py --claims claims.json --new draft.md --max-age-days 60 --json
  python revision_diff.py --selftest --json
"""
import argparse
import datetime
import difflib
import html
import json
import re
import sys
import tempfile
from pathlib import Path

MD_HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.*\S)[ \t]*$", re.M)
HTML_HEADING = re.compile(r"<h([1-6])[^>]*>(.*?)</h\1>", re.I | re.S)
LINK = re.compile(r"\]\(([^)\s]+)\)|href=[\"']([^\"']+)[\"']")


NUMBER = re.compile(r"(?<![\w.,/-])\d{1,3}(?:[.,\u00a0]\d{3})+(?:[.,]\d{1,2})?(?!\d)|(?<![\w.,/-])\d+(?:[.,]\d+)?(?![\d/])")
SENTENCE = re.compile(r"(?<=[.!?])\s+|\n+")
# condition family -> wording in English and Turkish; any member keeps the condition
CONDITIONS = {
    "minimum": r"\b(?:from|at least|minimum|starting at|en az|asgari|itibaren|ba\u015flayan|ba\u015flang\u0131\u00e7)\b",
    "maximum": r"\b(?:up to|at most|maximum|no more than|en fazla|en \u00e7ok|azami|kadar)\b",
    "approximate": r"\b(?:about|approximately|around|yakla\u015f\u0131k|ortalama|civar\u0131\w*)\b",
    "per_week": r"\b(?:per week|weekly|a week|haftal\u0131k|haftada)\b",
    "per_month": r"\b(?:per month|monthly|a month|ayl\u0131k|ayda)\b",
    "per_year": r"\b(?:per year|yearly|annual|y\u0131ll\u0131k|y\u0131lda)\b",
    "excluded": r"\b(?:excluding|not included|excl|hari\u00e7|dahil de\u011fil\w*)\b",
    "discounted": r"\b(?:discounted|reduced|promotional|indirimli|kampanya\w*)\b",
}


def facts(source, draft):
    """Numbers without a source, and numbers that lost the condition the source gave them."""
    def index(text):
        found = {}
        for sentence in SENTENCE.split(re.sub(r"\]\([^)]*\)|<[^>]+>|https?://\S+", " ", text)):
            conds = {k for k, rx in CONDITIONS.items() if re.search(rx, sentence, re.I)}
            for m in NUMBER.finditer(sentence):
                key = re.sub(r"[.,\u00a0](?=\d{3}(?!\d))", "", m.group(0)).replace(",", ".")
                found.setdefault(key, []).append((conds, sentence.strip()[:160]))
        return found

    src, new = index(source), index(draft)
    unsourced = [{"number": n, "sentence": v[0][1]} for n, v in new.items() if n not in src]
    lost = []
    for n, uses in new.items():
        # a condition counts only when every source sentence with this number carries it
        needed = set.intersection(*(c for c, _ in src[n])) if n in src else set()
        for conds, sentence in uses:
            if needed - conds:
                lost.append({"number": n, "missing": sorted(needed - conds), "sentence": sentence})
    return {"status": "warn" if unsourced or lost else "ok", "numbers_in_draft": len(new),
            "unsourced_numbers": unsourced, "conditions_lost": lost}


# claim fields and their accepted names (English, Turkish)
FIELDS = {"claim": ("claim", "iddia"), "source": ("source", "kaynak"), "url": ("url", "adres"), "read_on": ("read_on", "okundu"),
          "scope": ("scope", "kapsam"), "effective": ("effective", "yururluk"), "support": ("support", "destek")}
SUPPORT = {"full": "full", "tam": "full", "partial": "partial", "kismi": "partial", "k\u0131smi": "partial", "none": "none", "yok": "none"}


def number_keys(text):
    text = html.unescape(re.sub(r"\]\([^)]*\)|<[^>]+>|https?://\S+", " ", text))
    return {re.sub(r"[.,\u00a0](?=\d{3}(?!\d))", "", m.group(0)).replace(",", ".") for m in NUMBER.finditer(text)}


def claims(rows, draft, today, max_age=60):
    """Gaps in the claim table, and numbers of the draft that no claim covers."""
    problems, known = [], set()
    for i, raw in enumerate(rows, 1):
        row = {k: str(next((raw[n] for n in names if raw.get(n)), "")).strip() for k, names in FIELDS.items()}
        known |= number_keys(" ".join((row["claim"], row["scope"], row["effective"], row["read_on"])))
        lacking = [k for k in ("claim", "source", "url", "read_on", "scope") if not row[k]]
        if lacking:
            problems.append({"claim": i, "issue": "missing_fields", "detail": lacking})
        if row["url"] and not row["url"].startswith("https://"):
            problems.append({"claim": i, "issue": "address_not_https", "detail": row["url"][:120]})
        support = SUPPORT.get(row["support"].lower(), "")
        if support in ("", "none"):
            problems.append({"claim": i, "issue": "unsupported" if support else "support_not_stated", "detail": row["claim"][:120]})
        try:
            age = (today - datetime.date.fromisoformat(row["read_on"])).days
            if age > max_age or age < 0:
                problems.append({"claim": i, "issue": "read_too_long_ago" if age > 0 else "read_in_future", "detail": row["read_on"]})
        except ValueError:
            if row["read_on"]:
                problems.append({"claim": i, "issue": "bad_date", "detail": row["read_on"]})
    # years and list numbers up to 10 carry no fact of their own
    loose = sorted((n for n in number_keys(draft) - known if not re.fullmatch(r"(?:19|20)\d\d|\d|10", n)), key=float)
    hard = [p for p in problems if p["issue"] in ("missing_fields", "unsupported", "support_not_stated", "bad_date")]
    return {"status": "fail" if hard or not rows else ("warn" if problems or loose else "ok"),
            "claims": len(rows), "problems": problems, "numbers_without_claim": loose}


def headings(text):
    out = [f"h{len(m.group(1))}: {m.group(2).strip()}" for m in MD_HEADING.finditer(text)]
    out += [f"h{m.group(1)}: {m.group(2).strip()}" for m in HTML_HEADING.finditer(text)]
    return out


def links(text):
    return sorted({a or b for a, b in LINK.findall(text)})


def compare(old, new, min_sim):
    ow, nw = len(old.split()), len(new.split())
    ratio = difflib.SequenceMatcher(None, old, new, autojunk=False).ratio()
    oh, nh = headings(old), headings(new)
    ol, nl = links(old), links(new)
    diff = list(difflib.unified_diff(old.splitlines(), new.splitlines(), "old", "new", n=0, lineterm=""))
    flags = []
    if ratio < min_sim:
        flags.append("low_similarity")
    removed_h = [h for h in oh if h not in nh]
    removed_l = [x for x in ol if x not in nl]
    if removed_h:
        flags.append("headings_removed")
    if removed_l:
        flags.append("links_removed")
    return {
        "status": "warn" if flags else "ok",
        "words_old": ow, "words_new": nw, "word_delta": nw - ow,
        "similarity": round(ratio, 3),
        "headings_added": [h for h in nh if h not in oh],
        "headings_removed": removed_h,
        "links_added": [x for x in nl if x not in ol],
        "links_removed": removed_l,
        "flags": flags,
        "diff_preview": diff[:40],
    }


def selftest():
    old = "# Title\n\nIntro with [link](/a).\n\n## Part\n\nBody text.\n"
    new = "# Title\n\nIntro with [link](/a) and more.\n\n## Part\n\nBody text improved.\n\n## FAQ\n\nQ?\n"
    res = compare(old, new, 0.4)
    assert res["status"] == "ok" and "h2: FAQ" in res["headings_added"], res
    bad = compare(old, "# Title\n\nCompletely different.\n", 0.4)
    assert "headings_removed" in bad["flags"] and "links_removed" in bad["flags"]
    src = "Fees start from 1,250 EUR per week, excluding exam fee. Classes have at most 12 students."
    good = facts(src, "The weekly fee starts from 1,250 EUR, excluding the exam. At most 12 students.")
    assert good["status"] == "ok", good
    poor = facts(src, "The fee is 1,250 EUR. At most 12 students and 9 classrooms.")
    assert poor["unsourced_numbers"][0]["number"] == "9", poor
    assert poor["conditions_lost"][0]["missing"] == ["excluded", "minimum", "per_week"], poor
    day = datetime.date(2026, 3, 10)
    row = {"claim": "The fee is 90 euro for adults", "source": "Office", "url": "https://a.test/", "read_on": "2026-03-01",
           "scope": "adults over 12", "support": "full"}
    assert claims([row], "Adults over 12 pay 90 euro in 2026.", day)["status"] == "ok"
    gap = claims([row, {**row, "support": "none", "read_on": "2025-01-01"}], "It costs 95 euro.", day)
    assert gap["status"] == "fail" and gap["numbers_without_claim"] == ["95"], gap
    assert [p["issue"] for p in gap["problems"]] == ["unsupported", "read_too_long_ago"], gap
    with tempfile.TemporaryDirectory() as tmp:
        a, b = Path(tmp) / "a.md", Path(tmp) / "b.md"
        a.write_text(old, encoding="utf-8")
        b.write_text(new, encoding="utf-8")
        assert compare(a.read_text(encoding="utf-8"), b.read_text(encoding="utf-8"), 0.4)["word_delta"] > 0
    return {"status": "ok", "selftest": "revision_diff"}


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows pipes default to the ANSI code page
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--old", nargs="+", help="old version; with --facts one or more source files")
    p.add_argument("--new")
    p.add_argument("--min-similarity", type=float, default=0.4)
    p.add_argument("--facts", action="store_true", help="check draft numbers and their conditions against the source")
    p.add_argument("--claims", help="claim table (JSON list) to check the draft --new against")
    p.add_argument("--max-age-days", type=int, default=60)
    p.add_argument("--json", action="store_true")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args(argv)
    if a.selftest:
        result = selftest()
    elif a.claims:
        try:
            rows = json.loads(Path(a.claims).read_text(encoding="utf-8"))
            result = claims(rows, Path(a.new or "").read_text(encoding="utf-8"), datetime.date.today(), a.max_age_days)
        except (OSError, ValueError, AttributeError, TypeError) as e:
            result = {"status": "fail", "error": f"--claims and --new must be readable: {e}"}
    elif not (a.old and a.new and all(Path(x).is_file() for x in [*a.old, a.new])):
        result = {"status": "fail", "error": "--old and --new must be existing files"}
    else:
        old = [Path(x).read_text(encoding="utf-8", errors="replace") for x in a.old]
        new = Path(a.new).read_text(encoding="utf-8", errors="replace")
        result = facts("\n".join(old), new) if a.facts else compare(old[0], new, a.min_similarity)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 1 if result["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
