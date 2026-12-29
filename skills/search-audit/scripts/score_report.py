#!/usr/bin/env python3
"""Compute SEO / GEO / AEO scores from a findings file (.toon default, .json accepted).

Each area starts at 100 and loses points per finding by severity (critical 25,
high 15, medium 7, low 3, floor 0). The overall score is the mean of the three
areas. Status: ok when every area >= 80, warn when any is below 80, fail when
any is below 50. A finding may carry basis: fact (read on the page, the default),
measured (own data) or estimate; estimates are counted apart and never lower a score.
--base FILE compares with an earlier findings file. --queries BEFORE AFTER reads
two search-console exports (query, page, clicks, impressions, position) of equal
length and lists pages that lost clicks and queries that several pages share;
both are leads to look at, not verdicts. Read-only unless --write is given, which stores the computed
scores back into the file's "scores" object.

Usage:
  python score_report.py --findings findings.toon --json
  python score_report.py --findings findings.toon --write --json
  python score_report.py --findings new.toon --base old.toon --json
  python score_report.py --queries september.csv october.csv --json
  python score_report.py --selftest --json
"""
import argparse
import csv
import json
import sys
import tempfile
from pathlib import Path

def toon_codec():
    """TOON codec shared through the sibling welcome skill (same audited implementation)."""
    here = Path(__file__).resolve().parent
    for folder in (here, here.parents[1] / "welcome" / "scripts", *(p / "tools" for p in here.parents)):
        if (folder / "_toon.py").is_file():
            sys.path.insert(0, str(folder))
            try:
                import _toon
                return _toon
            finally:
                sys.path.pop(0)
    raise RuntimeError("TOON codec not found: install the welcome skill next to this one.")


def read_findings(path):
    text = Path(path).read_text(encoding="utf-8")
    return toon_codec().loads(text) if str(path).endswith(".toon") else json.loads(text)


def write_findings(path, data):
    if str(path).endswith(".toon"):
        text = toon_codec().dumps(data) + "\n"
    else:
        text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    Path(path).write_text(text, encoding="utf-8")


PENALTY = {"critical": 25, "high": 15, "medium": 7, "low": 3}
AREAS = ("seo", "geo", "aeo")


BASIS = ("fact", "measured", "estimate")


def compare(old, new):
    """Areas that fell and findings that are new since the earlier file."""
    before, after = score(old)["scores"], score(new)["scores"]
    known = {str(f.get("id")) for f in old.get("findings", [])}
    fresh = [f.get("id") for f in new.get("findings", [])
             if str(f.get("id")) not in known and str(f.get("severity", "")).lower() in ("critical", "high")]
    change = {a: after[a] - before[a] for a in before}
    return {"change": change, "new_serious_findings": fresh,
            "regression": bool(fresh) or any(v < -5 for v in change.values())}


def score(data):
    scores = {a: 100 for a in AREAS}
    counts = {a: {k: 0 for k in PENALTY} for a in AREAS}
    unknown, basis = [], {b: 0 for b in BASIS}
    for f in data.get("findings", []):
        area = str(f.get("area", "")).lower()
        sev = str(f.get("severity", "")).lower()
        if area not in AREAS or sev not in PENALTY:
            unknown.append(f.get("id", "?"))
            continue
        kind = str(f.get("basis") or "fact").lower()
        if kind not in BASIS:
            unknown.append(f.get("id", "?"))
            continue
        basis[kind] += 1
        if kind == "estimate":
            continue
        counts[area][sev] += 1
        scores[area] = max(0, scores[area] - PENALTY[sev])
    overall = round(sum(scores.values()) / len(AREAS))
    low = min(scores.values())
    status = "fail" if low < 50 else ("warn" if low < 80 else "ok")
    return {"status": status, "scores": {**scores, "overall": overall},
            "finding_counts": counts, "basis_counts": basis, "unrecognized_findings": unknown}


COLUMNS = {"query": ("query", "top queries", "sorgu", "en \u00e7ok yap\u0131lan sorgular"), "page": ("page", "top pages", "sayfa", "url"),
           "clicks": ("clicks", "t\u0131klamalar", "tik"), "impressions": ("impressions", "g\u00f6sterimler", "gosterim"),
           "position": ("position", "konum", "ortalama konum")}


def number(text):
    text = str(text).strip().replace("%", "").replace("\u00a0", "")
    if "," in text and "." not in text and len(text.rsplit(",", 1)[1]) != 3:
        text = text.replace(",", ".")  # decimal comma
    try:
        return float(text.replace(",", ""))
    except ValueError:
        return 0.0


def read_queries(path):
    """Rows of a CSV or TSV export; the header may be English or Turkish."""
    lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    if not lines:
        raise ValueError(f"{path} is empty")
    delimiter = max("\t;,", key=lines[0].count)
    header, *rows = list(csv.reader(lines, delimiter=delimiter))
    names = [h.strip().lower() for h in header]
    at = {k: next((names.index(n) for n in options if n in names), None) for k, options in COLUMNS.items()}
    lacking = [k for k in ("query", "page", "clicks", "impressions") if at[k] is None]
    if lacking:
        raise ValueError(f"{path}: column missing: {', '.join(lacking)}")
    out = []
    for r in rows:
        if len(r) < len(header):
            continue
        out.append({"query": r[at["query"]].strip(), "page": r[at["page"]].strip().split("#")[0],
                    **{k: number(r[at[k]]) if at[k] is not None else 0.0 for k in ("clicks", "impressions", "position")}})
    return out


def queries(before, after, min_impressions=50):
    """Pages that lost clicks between two equal periods, and queries split over several pages."""
    def by_page(rows):
        out = {}
        for r in rows:
            page = out.setdefault(r["page"], {"clicks": 0.0, "impressions": 0.0})
            page["clicks"] += r["clicks"]
            page["impressions"] += r["impressions"]
        return out

    old, new = by_page(before), by_page(after)
    decay = []
    for page, o in old.items():
        n = new.get(page, {"clicks": 0.0, "impressions": 0.0})
        if o["clicks"] >= 5 and n["clicks"] <= o["clicks"] * 0.7:
            # fewer impressions = lost visibility; same impressions = the result is seen but not chosen
            cause = "visibility" if n["impressions"] <= o["impressions"] * 0.8 else "click_rate"
            decay.append({"page": page, "clicks": [int(o["clicks"]), int(n["clicks"])],
                          "impressions": [int(o["impressions"]), int(n["impressions"])], "cause": cause})
    shared = {}
    for r in after:
        shared.setdefault(r["query"], []).append(r)
    split = []
    for query, rows in shared.items():
        total = sum(r["impressions"] for r in rows)
        # a second page counts only with a real share; a stray impression is not competition
        real = sorted((r for r in rows if r["impressions"] >= total * 0.2), key=lambda r: -r["impressions"])
        if total >= min_impressions and len(real) > 1:
            split.append({"query": query, "impressions": int(total), "pages": [
                {"page": r["page"], "impressions": int(r["impressions"]), "position": round(r["position"], 1)} for r in real]})
    decay.sort(key=lambda d: d["clicks"][1] - d["clicks"][0])
    split.sort(key=lambda d: -d["impressions"])
    return {"status": "warn" if decay or split else "ok", "lost_clicks": decay, "shared_queries": split,
            "rows": [len(before), len(after)]}


def selftest():
    data = {"findings": [
        {"id": "a", "area": "seo", "severity": "high"},
        {"id": "b", "area": "seo", "severity": "low"},
        {"id": "c", "area": "geo", "severity": "critical"},
        {"id": "d", "area": "xyz", "severity": "low"},
    ]}
    res = score(data)
    assert res["scores"]["seo"] == 82 and res["scores"]["geo"] == 75 and res["scores"]["aeo"] == 100, res
    assert res["status"] == "warn" and res["unrecognized_findings"] == ["d"]
    guess = {"findings": data["findings"] + [{"id": "e", "area": "seo", "severity": "high", "basis": "estimate"}]}
    assert score(guess)["scores"] == res["scores"] and score(guess)["basis_counts"]["estimate"] == 1
    diff = compare({"findings": data["findings"][:2]}, data)
    assert diff["regression"] and diff["new_serious_findings"] == ["c"] and diff["change"]["geo"] == -25, diff
    old = [{"query": "a", "page": "/x", "clicks": 20, "impressions": 400, "position": 4},
           {"query": "b", "page": "/y", "clicks": 10, "impressions": 100, "position": 3}]
    new = [{"query": "a", "page": "/x", "clicks": 8, "impressions": 390, "position": 5},
           {"query": "b", "page": "/y", "clicks": 9, "impressions": 60, "position": 3},
           {"query": "b", "page": "/x", "clicks": 0, "impressions": 40, "position": 9}]
    found = queries(old, new)
    assert [(d["page"], d["cause"]) for d in found["lost_clicks"]] == [("/x", "click_rate")], found
    assert [d["query"] for d in found["shared_queries"]] == ["b"] and queries(old, old)["status"] == "ok", found
    assert (number("1,234"), number("8,5"), number("%0.4")) == (1234.0, 8.5, 0.4)
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("findings.json", "findings.toon"):
            f = Path(tmp) / name
            write_findings(f, data)
            loaded = read_findings(f)
            loaded["scores"] = score(loaded)["scores"]
            write_findings(f, loaded)
            assert read_findings(f)["scores"]["overall"] == 86
    return {"status": "ok", "selftest": "score_report"}


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows pipes default to the ANSI code page
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--findings", help="path to findings.toon (or .json)")
    p.add_argument("--base", help="earlier findings file to compare with")
    p.add_argument("--queries", nargs=2, metavar=("BEFORE", "AFTER"), help="two exports of equal length to compare")
    p.add_argument("--min-impressions", type=int, default=50)
    p.add_argument("--write", action="store_true", help="store computed scores in the file")
    p.add_argument("--json", action="store_true")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args(argv)
    if a.selftest:
        result = selftest()
    elif a.queries:
        try:
            result = queries(read_queries(a.queries[0]), read_queries(a.queries[1]), a.min_impressions)
        except (OSError, ValueError) as e:
            result = {"status": "fail", "error": str(e)}
    elif not a.findings or not Path(a.findings).is_file():
        result = {"status": "fail", "error": "--findings missing or not found"}
    else:
        try:
            path = Path(a.findings)
            data = read_findings(path)
            result = score(data)
            if a.base:
                result["compared"] = compare(read_findings(a.base), data)
                if result["compared"]["regression"] and result["status"] == "ok":
                    result["status"] = "warn"
            if a.write:
                data["scores"] = result["scores"]
                write_findings(path, data)
                result["written"] = str(path)
        except (ValueError, RuntimeError) as e:
            result = {"status": "fail", "error": f"unreadable findings: {e}"}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 1 if result["status"] == "fail" else 0


if __name__ == "__main__":
    sys.exit(main())
