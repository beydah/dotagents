"""Lint a Canva brief before generation and print the prompt to send.

Input is templates/brief.toon filled in (or the same keys as JSON). Errors stop generation: a font without
Turkish letters, unreadable colours, placeholder text, a missing field or a page size that differs from the
user's reference cannot be repaired cheaply later. With `options` rows the brief describes several proposals
of one job: each option is one page, carries every text, and gets its own checks and its own prompt.
"""
import argparse
import importlib.util
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
TURKISH = set("ğĞşŞıİçÇöÖüÜ")
PLACEHOLDER = re.compile(r"lorem ipsum|\{\{|\bTODO\b|\bTBD\b|\bx{3,}\b|your (?:text|name|logo) here|buraya (?:metin|yaz)", re.I)
MOOD = re.compile(r"\b(stunning|beautiful|cinematic|epic|high[- ]quality|premium|modern|eye[- ]catching|professional|şık|kaliteli|etkileyici|profesyonel|göz alıcı)\b", re.I)
WORD_LIMIT = {"social": 35, "story": 25, "presentation": 40, "poster": 60, "info_poster": 240, "flyer": 120, "document": 350}


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _toon():
    """TOON codec: this folder, the sibling welcome skill, then a parent kit's tools/."""
    cands = [HERE / "_toon.py", HERE.parents[1] / "welcome" / "scripts" / "_toon.py"]
    cands += [p / "tools" / "_toon.py" for p in HERE.parents]
    for cand in cands:
        if cand.is_file():
            return _load("_toon", cand)
    raise RuntimeError("TOON codec not found: use a .json input or install the welcome skill next to this one.")


def read_data(path):
    text = Path(path).read_text(encoding="utf-8")
    return _toon().loads(text) if str(path).endswith(".toon") else json.loads(text)


def contrast(a, b):
    def lum(color):
        rgb = bytes.fromhex(str(color).lstrip("#"))
        if len(rgb) != 3:
            raise ValueError(f"expected a six digit hex colour, got {color!r}")
        lin = [x / 255 / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4 for x in rgb]
        return .2126 * lin[0] + .7152 * lin[1] + .0722 * lin[2]
    lo, hi = sorted((lum(a), lum(b)))
    return round((hi + .05) / (lo + .05), 2)


def option_rows(b):
    """Filled rows of `options`, each with a page number (its position when none is given)."""
    rows = [r for r in b.get("options") or [] if str(r.get("name") or r.get("idea") or "").strip()]
    return [{**r, "page": int(r.get("page") or i)} for i, r in enumerate(rows, 1)]


def as_single(b, row):
    """The brief of one option: its own fonts, colours and idea, everything else shared."""
    fonts, palette = b.get("fonts") or {}, b.get("palette") or {}
    layout = ". ".join(str(x).strip().rstrip(".") for x in (row.get("idea"), b.get("layout")) if str(x or "").strip())
    return {**b, "options": [], "pages": 1, "layout": layout,
            "fonts": {**fonts, "heading": row.get("heading") or "", "body": row.get("body") or ""},
            "palette": {**palette, **{k: row[k] for k in ("background", "text", "accent") if str(row.get(k) or "").strip()}}}


def lint_look(b, joined, turkish, table, fc, label=""):
    """Fonts and colours of one design (or of one option, named by `label`)."""
    errors, warnings = [], []
    fonts, palette = b.get("fonts") or {}, b.get("palette") or {}
    for role in ("heading", "body"):
        font = str(fonts.get(role) or "").strip()
        if not font:
            errors.append(f"{label}missing: fonts.{role}")
            continue
        res = fc.check(font, table)
        if turkish and res["verdict"] == "unsafe":
            errors.append(f"{label}font {font} lacks {res['missing']}; use {res['use_instead']}")
        elif res["verdict"] == "unknown":
            hint = "write one font per field" if "," in font else "run font_check.py --online and look at the rendered page"
            warnings.append(f"{label}font {font} is unmeasured: {hint}")
        elif "₺" in joined and res["verdict"] == "safe" and not res["lira"]:
            warnings.append(f"{label}font {font} has no lira sign: write TL or pick a font with lira=yes")
    if palette.get("text") and palette.get("background"):
        ratio = contrast(palette["text"], palette["background"])
        if ratio < 4.5:
            errors.append(f"{label}text/background contrast is {ratio}:1; at least 4.5:1 is needed")
    else:
        errors.append(f"{label}missing: palette.text and palette.background")
    return errors, warnings


def lint_reference(b):
    ref = b.get("reference") or {}
    if not str(ref.get("source") or "").strip() or ref.get("keep_size") is False:
        return [], []
    want, have = [tuple(int(d.get(k) or 0) for k in ("width", "height")) for d in (ref, b)]
    if not all(want):
        return [], ["the reference's page size is not filled in: read it, every option keeps that size and orientation"]
    if want != have:
        return [f"page size {have[0]}x{have[1]} differs from the reference {want[0]}x{want[1]}: use the reference's size, "
                "or set reference.keep_size to false after the user asked for another one"], []
    return [], []


def lint_options(b, rows):
    errors, warnings = [], []
    wanted = int(b.get("pages") or 1)
    if len(rows) != wanted or sorted(r["page"] for r in rows) != list(range(1, len(rows) + 1)):
        errors.append(f"{len(rows)} options but pages is {wanted}: one page per option, numbered from 1")
    if any(int(t.get("page") or 1) != 1 for t in b.get("exact_text") or []):
        errors.append("with options every exact_text row has page 1: each option carries all of the text")
    for i, a in enumerate(rows):
        for c in rows[i + 1:]:
            same = [k for k in ("idea", "heading", "background") if str(a.get(k) or "").strip().lower() == str(c.get(k) or "").strip().lower()]
            if "idea" in same or len(same) == 2:
                warnings.append(f"options {a['page']} and {c['page']} look alike ({', '.join(same)}): give each its own idea")
    return errors, warnings


def lint(b):
    errors, warnings = lint_reference(b)
    rows = option_rows(b)
    texts = [t for t in b.get("exact_text") or [] if str(t.get("text", "")).strip()]
    for key in ("design_type", "format", "goal", "headline"):
        if not str(b.get(key) or "").strip():
            errors.append(f"missing: {key}")
    if not texts:
        errors.append("missing: exact_text (the words that must appear)")
    joined = " ".join(str(t["text"]) for t in texts)

    fc = _load("font_check", HERE / "font_check.py")
    table = fc.load_table()
    turkish = str(b.get("language") or "tr").lower().startswith("tr")
    looks = [(as_single(b, r), f"option {r['page']} {r.get('name') or ''}".strip() + ": ") for r in rows] or [(b, "")]
    parts = [lint_look(one, joined, turkish, table, fc, label) for one, label in looks]
    for more_errors, more_warnings in parts + ([lint_options(b, rows)] if rows else []):
        errors += more_errors
        warnings += more_warnings

    head = str(b.get("headline") or "")
    if head and head not in [str(t["text"]) for t in texts]:
        errors.append("headline is not in exact_text")
    if len(head.split()) > 7:
        warnings.append(f"headline has {len(head.split())} words; 7 or fewer reads faster")
    if "|" in joined:
        warnings.append("text contains '|': write separate lines, the separator is often printed as is")
    if PLACEHOLDER.search(joined):
        errors.append("placeholder text found in exact_text")
    if turkish and len(joined) > 60 and not TURKISH & set(joined):
        warnings.append("no Turkish letter in a long Turkish text: was it typed without ğ ş ı ç ö ü?")
    limit = WORD_LIMIT.get(str(b.get("design_type")))
    if b.get("design_type") and not limit:
        warnings.append(f"design_type {b['design_type']} is unknown; use one of {', '.join(WORD_LIMIT)}")
    pages = {}
    for t in texts:
        pages.setdefault(int(t.get("page") or 1), []).append(t)
    for page, rows in sorted(pages.items()):
        words = sum(len(str(t["text"]).split()) for t in rows)
        if limit and words > limit:
            hint = "; a poster that lists a whole programme is an info_poster" if b["design_type"] in ("poster", "flyer") else ""
            warnings.append(f"page {page} has {words} words; {limit} is the limit for {b['design_type']}{hint}")
        if sum(1 for t in rows if t.get("role") == "cta") > 1:
            warnings.append(f"page {page} has more than one call to action; names and phones get the role contact")
    wanted = int(b.get("pages") or 1)
    if pages and max(pages) > wanted:
        errors.append(f"exact_text uses page {max(pages)} but pages is {wanted}")
    vague = sorted({m.lower() for k in ("style", "layout", "imagery") for m in MOOD.findall(str(b.get(k) or ""))})
    if vague and not any(str(v or "").strip() for v in (b.get("look") or {}).values()):
        warnings.append(f"{', '.join(vague)}: not observable; fill look (shape, light, edge, detail) with things one can see")
    if not b.get("sources_checked"):
        warnings.append("sources_checked is false: confirm dates, prices and names with the user's source")
    return errors, warnings


def prompt(b):
    fonts, pal = b.get("fonts") or {}, b.get("palette") or {}
    pages = int(b.get("pages") or 1)
    turkish = str(b.get("language") or "tr").lower().startswith("tr")
    out = [f"Design format: {b['format']}, exactly {pages} page{'s; each page shows only its own text' if pages > 1 else ''}.",
           f"Goal: {b['goal']}"]
    if b.get("audience"):
        out.append(f"Audience: {b['audience']}")
    out.append("Text to appear exactly as written, nothing else:")
    for t in b["exact_text"]:
        where = f"page {t.get('page') or 1}, " if pages > 1 else ""
        out.append(f"- ({where}{t.get('role') or 'text'}) \"{t['text']}\"")
    if turkish:
        out.append("All visible text is Turkish. Keep every ğ, ş, ı, İ, ç, ö and ü; capital i is İ, capital ı is I.")
    fb = f" If one is unavailable use {fonts['fallback']}." if fonts.get("fallback") else ""
    out.append(f"Fonts: {fonts['heading']} for headings, {fonts['body']} for everything else, no third font.{fb}")
    colours = f"background {pal['background']}, text {pal['text']}"
    if pal.get("accent"):
        shape_only = ", only as a shape or band, never as text on the background" if contrast(pal["accent"], pal["background"]) < 3 else ""
        colours += f", accent {pal['accent']} for one element per page{shape_only}"
    out.append(f"Colours: {colours}.")
    ending = "one call to action" if any(t.get("role") == "cta" for t in b["exact_text"]) else "no button or call to action, the text has none"
    out.append(f"Hierarchy: \"{b['headline']}\" is by far the largest text; then supporting facts; {ending}.")
    if b.get("layout"):
        out.append(f"Layout: {b['layout']}")
    out.append("Leave wide margins, align to one left edge or one centre axis, and leave empty space.")
    if b.get("imagery"):
        out.append(f"Imagery: {b['imagery']}")
    if b.get("style"):
        out.append(f"Style: {b['style']}")
    look = [f"{k} {str(v).strip()}" for k, v in (b.get("look") or {}).items() if str(v or "").strip()]
    if look:
        out.append(f"Look: {'; '.join(look)}.")
    if pages > 1:
        out.append("All pages are one set: same margins, same headline position and size, same two fonts, same image treatment and light direction.")
    out.append("No words, signs or lettering inside photos or illustrations.")
    kit = str(b.get("brand_kit") or "").strip()
    out.append(f"Do not add facts, dates, prices, phone numbers, addresses, {'' if kit else 'logos, '}reviews or statistics.")
    if kit:
        out.append("The only logo allowed is the one in the brand kit; invent no other logo.")
    for item in b.get("avoid") or []:
        out.append(f"Avoid: {item}")
    return "\n".join(out)


EXAMPLE = {"design_type": "social", "format": "Instagram post (4:5)", "goal": "Kayıt almak", "headline": "Yaz okulu kayıtları başladı",
           "pages": 1, "language": "tr", "sources_checked": True,
           "exact_text": [{"page": 1, "role": "headline", "text": "Yaz okulu kayıtları başladı"}, {"page": 1, "role": "cta", "text": "Şimdi başvur"}],
           "fonts": {"heading": "Montserrat", "body": "Inter"}, "palette": {"text": "#161C2E", "background": "#FFFFFF"}}


def run(b):
    errors, warnings = lint(b)
    status = "fail" if errors else "warn" if warnings else "ok"
    res = {"status": status, "errors": errors, "warnings": warnings, "prompt": ""}
    rows = option_rows(b)
    if rows:
        res["prompts"] = [] if errors else [{"page": r["page"], "name": r.get("name") or "", "prompt": prompt(as_single(b, r))} for r in rows]
    elif not errors:
        res["prompt"] = prompt(b)
    return res


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--input", type=Path, help="brief .toon or .json")
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    try:
        if a.selftest:
            bad = dict(EXAMPLE, fonts={"heading": "Lilita One", "body": "Inter"})
            good = run(EXAMPLE)["status"] == "ok" and run(bad)["status"] == "fail"
            print(json.dumps({"status": "ok" if good else "fail"}))
            return 0 if good else 1
        if not a.input:
            p.error("--input is required")
        res = run(read_data(a.input))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as error:
        res = {"status": "fail", "error": f"{type(error).__name__}: {error}"}
    print(json.dumps(res, ensure_ascii=True))
    return 1 if res["status"] == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
