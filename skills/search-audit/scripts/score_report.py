#!/usr/bin/env python3
"""Compute SEO / GEO / AEO scores from a findings file (.toon default, .json accepted).

Each area starts at 100 and loses points per finding by severity (critical 25,
high 15, medium 7, low 3, floor 0). The overall score is the mean of the three
areas. Status: ok when every area >= 80, warn when any is below 80, fail when
any is below 50. A finding may carry basis: fact (read on the page, the default),
measured (own data) or estimate; estimates are counted apart and never lower a score.
--base FILE compares with an earlier findings file. Read-only unless --write is given, which stores the computed
scores back into the file's "scores" object.

Usage:
  python score_report.py --findings findings.toon --json
  python score_report.py --findings findings.toon --write --json
  python score_report.py --findings new.toon --base old.toon --json
  python score_report.py --selftest --json
"""
import argparse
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
    p.add_argument("--write", action="store_true", help="store computed scores in the file")
    p.add_argument("--json", action="store_true")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args(argv)
    if a.selftest:
        result = selftest()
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
