#!/usr/bin/env python3
"""Check that a research brief stays concise and includes recommendation + caveats. Read-only."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path


def check_brief(path: Path, max_words: int = 900) -> dict:
    text = path.read_text(encoding="utf-8", errors="replace")
    words = len(re.findall(r"\b\w+\b", text))
    low = text.lower()
    issues: list[str] = []
    if words > max_words:
        issues.append(f"brief too long: {words} words > {max_words}")
    if "recommend" not in low and "decision" not in low:
        issues.append("missing clear recommendation or decision headline")
    if "caveat" not in low and "risk" not in low and "unknown" not in low:
        issues.append("missing caveats, risks or unknowns section")
    return {"status": "fail" if issues else "pass", "words": words, "max_words": max_words, "issues": issues}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--doc", type=Path)
    ap.add_argument("--max-words", type=int, default=900)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = {"status": "ok", "default_max_words": 900}
    elif not a.doc or not a.doc.is_file():
        res = {"status": "fail", "issues": ["doc file missing"]}
    else:
        res = check_brief(a.doc, a.max_words)
    print(json.dumps(res, indent=2) if a.json else f"{res['status']}: {res.get('words', 0)} words")
    return 0 if res["status"] in ("ok", "pass") else 1


if __name__ == "__main__":
    sys.exit(main())
