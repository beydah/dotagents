"""Lint a Canva brief before generation and print the prompt to send.

Input is templates/brief.toon filled in (or the same keys as JSON). Errors stop generation: a font without
Turkish letters, unreadable colours, placeholder text or a missing field cannot be repaired cheaply later.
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
WORD_LIMIT = {"social": 35, "story": 25, "presentation": 40, "poster": 60, "flyer": 120, "document": 350}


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


def lint(b):
    errors, warnings = [], []
    fonts, palette = b.get("fonts") or {}, b.get("palette") or {}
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
    for role in ("heading", "body"):
        font = str(fonts.get(role) or "").strip()
        if not font:
            errors.append(f"missing: fonts.{role}")
            continue
        res = fc.check(font, table)
        if turkish and res["verdict"] == "unsafe":
            errors.append(f"font {font} lacks {res['missing']}; use {res['use_instead']}")
        elif res["verdict"] == "unknown":
            warnings.append(f"font {font} is unmeasured: run font_check.py --online and look at the rendered page")
        elif "₺" in joined and res["verdict"] == "safe" and not res["lira"]:
            warnings.append(f"font {font} has no lira sign: write TL or pick a font with lira=yes")

    if palette.get("text") and palette.get("background"):
        ratio = contrast(palette["text"], palette["background"])
        if ratio < 4.5:
            errors.append(f"text/background contrast is {ratio}:1; at least 4.5:1 is needed")
    else:
        errors.append("missing: palette.text and palette.background")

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
    pages = {}
    for t in texts:
        pages.setdefault(int(t.get("page") or 1), []).append(t)
    for page, rows in sorted(pages.items()):
        words = sum(len(str(t["text"]).split()) for t in rows)
        if limit and words > limit:
            warnings.append(f"page {page} has {words} words; {limit} is the limit for {b['design_type']}")
        if sum(1 for t in rows if t.get("role") == "cta") > 1:
            warnings.append(f"page {page} has more than one call to action")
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
        colours += f", accent {pal['accent']} for one element per page"
    out.append(f"Colours: {colours}.")
    out.append(f"Hierarchy: \"{b['headline']}\" is by far the largest text; then supporting facts; one call to action.")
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
    return {"status": status, "errors": errors, "warnings": warnings, "prompt": "" if errors else prompt(b)}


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
