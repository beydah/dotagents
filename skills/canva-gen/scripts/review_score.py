"""Turn a filled templates/review.toon into a verdict and the next step.

Passing needs 80/100, no dimension under 12/20, no hard fail and one viewed image per page: a design that nobody
looked at does not pass, whatever its scores say.
"""
import argparse
import importlib.util
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIMENSIONS = ("text_accuracy", "turkish_and_fonts", "hierarchy_and_layout", "contrast_and_legibility", "imagery_and_brand")
FONT = {"missing_glyph", "wrong_font"}  # repairable only where the edit tool can set a font (font_editable: true)
REGENERATE = {"wrong_format", "lettering_in_image"}
KNOWN = FONT | REGENERATE | {"wrong_fact", "missing_text", "invented_text", "clipped_text", "overlap", "unreadable_contrast",
                      "placeholder", "empty_page", "licence", "page_drift"}
MAX_ROUNDS = 3


def decide(r):
    scores = r.get("scores") or {}
    problems = [f"missing score: {d}" for d in DIMENSIONS if d not in scores]
    problems += [f"score out of 0-20: {d}" for d in DIMENSIONS if d in scores and not 0 <= float(scores[d]) <= 20]
    hard = [h if isinstance(h, str) else h.get("rule") for h in r.get("hard_fails") or []]
    problems += [f"unknown hard fail: {h}" for h in hard if h not in KNOWN]
    if "page_drift" in hard and int(r.get("pages") or 1) < 2:
        problems.append("page_drift needs at least two pages")
    if problems:
        raise ValueError("; ".join(problems))
    total = sum(float(scores[d]) for d in DIMENSIONS)
    low = [d for d in DIMENSIONS if float(scores[d]) < 12]
    pages, seen = int(r.get("pages") or 1), {str(v) for v in r.get("viewed_images") or [] if str(v).strip()}
    res = {"total": total, "low": low, "hard_fails": hard, "viewed": len(seen), "pages": pages}
    if len(seen) < pages:
        return dict(res, status="fail", next="look_at_pages", why=f"{len(seen)} of {pages} pages were viewed as images")
    if total >= 80 and not low and not hard:
        return dict(res, status="ok", next="deliver", why="passed")
    if r.get("existing_design"):
        return dict(res, status="fail", next="ask_user", why="existing design: show the findings and get one approval before editing")
    if int(r.get("round") or 1) >= MAX_ROUNDS:
        return dict(res, status="fail", next="hand_over", why="round limit reached: give the link and the open findings")
    stuck = set(hard) & (REGENERATE if r.get("font_editable") else REGENERATE | FONT)
    if stuck or total < 60:
        return dict(res, status="fail", next="regenerate", why="cannot be fixed with the editing tools" if stuck else "too weak to patch")
    return dict(res, status="fail", next="repair", why="fix the findings in one editing transaction, then view the pages again")


def _read(path):
    spec = importlib.util.spec_from_file_location("brief_prompt", HERE / "brief_prompt.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.read_data(path)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input", type=Path)
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    try:
        if a.selftest:
            base = {"scores": dict.fromkeys(DIMENSIONS, 18), "viewed_images": ["p1.png"], "hard_fails": []}
            fine = decide(base)["next"] == "deliver" and decide(dict(base, viewed_images=[]))["next"] == "look_at_pages" \
                and decide(dict(base, hard_fails=["missing_glyph"]))["next"] == "regenerate"
            print(json.dumps({"status": "ok" if fine else "fail"}))
            return 0 if fine else 1
        if not a.input:
            p.error("--input is required")
        res = decide(_read(a.input))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as error:
        res = {"status": "fail", "error": f"{type(error).__name__}: {error}"}
    print(json.dumps(res, ensure_ascii=True))
    return 1 if res["status"] == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
