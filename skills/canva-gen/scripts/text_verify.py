"""Compare the text inside a Canva design with the approved text, letter by letter.

--brief is the approved brief (exact_text rows). The design's text comes from --design (templates/design-text.toon
filled from the connector's text reading tool, or JSON with the same keys) or straight from an exported --pdf
(needs PyMuPDF or pypdf); --write saves what was read as the job's design-text record. With `options` in the
brief every page is one proposal and must carry all of the text. Line breaks and spacing are ignored; lost
Turkish letters, changed words, invented text, placeholders and empty pages are reported. It cannot see the
page: a font that draws ş as a box still returns a correct ş here, so the visual check stays mandatory.
"""
import argparse
import datetime
import difflib
import importlib.util
import json
import re
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
TO_ASCII = str.maketrans("ğĞşŞıİçÇöÖüÜâÂîÎûÛ", "gGsSiIcCoOuUaAiIuU")
BROKEN = re.compile("[\u25a1\u2610\u2612\u25af\ufffd]|Ä±|ÅŸ|Ã¼|Ã¶|Ã§|ÄŸ")
PLACEHOLDER = re.compile(r"lorem ipsum|your (?:paragraph |body )?text|add a (?:heading|subheading)|reallygreatsite|\{\{|buraya (?:metin|yaz)", re.I)


def _brief_tools():
    spec = importlib.util.spec_from_file_location("brief_prompt", HERE / "brief_prompt.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def squash(text):
    text = re.sub("[\u200b-\u200d\u2060\ufeff\u00ad]", "", unicodedata.normalize("NFC", str(text)))
    text = text.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", text).strip()


def tr_lower(text):
    """Length-preserving Turkish lower case, so positions stay valid."""
    return "".join({"İ": "i", "I": "ı"}.get(c, c.lower() if len(c.lower()) == 1 else c) for c in text)


def plain_lower(text):
    return "".join(c.lower() if len(c.lower()) == 1 else c for c in text)


def closest(needle, hay):
    """Best matching window of the page for a changed text: (ratio, words)."""
    words, size = hay.split(), max(1, len(needle.split()))
    best = (0.0, "")
    for width in {max(1, size - 1), size, size + 1}:
        for i in range(max(1, len(words) - width + 1)):
            part = " ".join(words[i:i + width])
            ratio = difflib.SequenceMatcher(None, tr_lower(needle), tr_lower(part)).ratio()
            if ratio > best[0]:
                best = (ratio, part)
    return best


def read_pdf(path):
    """Text of every page of an exported PDF, in the shape of design-text.toon."""
    try:
        import pymupdf
        with pymupdf.open(path) as doc:
            texts = ["\n".join(" ".join(b[4].split()) for b in page.get_text("blocks") if b[6] == 0) for page in doc]
    except ImportError:
        try:
            import pypdf
        except ImportError:
            raise RuntimeError("reading a PDF needs PyMuPDF (pip install pymupdf); without it fill design-text.toon and use --design") from None
        texts = [page.extract_text() or "" for page in pypdf.PdfReader(path).pages]
    return {"design_id": "", "design_url": "", "read_at": datetime.date.today().isoformat(), "tool": f"text of {Path(path).name}",
            "pages": [{"page": i, "text": t} for i, t in enumerate(texts, 1)]}


def save(design, path, tools):
    """Write the read text as .toon or .json; id and address of an existing record are kept."""
    if path.is_file():
        design = {**design, **{k: v for k, v in tools.read_data(path).items() if k in ("design_id", "design_url") and v}}
    text = tools._toon().dumps(design) if path.suffix == ".toon" else json.dumps(design, ensure_ascii=False, indent=1)
    path.write_text(text, encoding="utf-8", newline="\n")


def verify_options(brief, design, rows):
    """Several proposals of one job: page N is option N and holds every approved text."""
    shown = {}
    for row in design.get("pages") or []:
        n = int(row.get("page") or 1)
        shown[n] = (shown.get(n, "") + "\n" + str(row.get("text") or "")).strip()
    findings, checked, single = [], 0, {**brief, "options": [], "pages": 1}
    for page in sorted(shown):
        res = verify(single, {"pages": [{"page": 1, "text": shown[page]}]})
        checked += res["checked"]
        findings += [{**f, "page": page} for f in res["findings"]]
    if sorted(shown) != sorted(int(r.get("page") or i) for i, r in enumerate(rows, 1)):
        findings.append({"level": "fail", "rule": "page_count", "page": 0, "detail": f"{len(shown)} pages, {len(rows)} options expected"})
    levels = {f["level"] for f in findings}
    return {"status": "fail" if "fail" in levels else "warn" if levels else "ok", "checked": checked, "options": len(rows), "findings": findings}


def verify(brief, design):
    rows = [r for r in brief.get("options") or [] if str(r.get("name") or r.get("idea") or "").strip()]
    if rows:
        return verify_options(brief, design, rows)
    turkish = str(brief.get("language") or "tr").lower().startswith("tr")
    pages = {}
    for row in design.get("pages") or []:
        n = int(row.get("page") or 1)
        pages[n] = squash(pages.get(n, "") + " " + str(row.get("text") or ""))
    left, findings = dict(pages), []

    def add(level, rule, page, detail):
        findings.append({"level": level, "rule": rule, "page": page, "detail": detail})

    def find(want, page):
        for rule, fold in (("exact", str), ("case", tr_lower), ("latin_case", plain_lower),
                           ("letters_lost", lambda s: plain_lower(s.translate(TO_ASCII)))):
            at = fold(left[page]).find(fold(want))
            if at >= 0:
                got = left[page][at:at + len(want)]
                left[page] = left[page][:at] + " \n " + left[page][at + len(want):]
                return rule, got
        # Some text readers drop the line break inside a text box ("kampıkayıtları"): compare without spaces.
        spots = [i for i, c in enumerate(left[page]) if not c.isspace()]
        bare = tr_lower(re.sub(r"\s", "", want))
        at = tr_lower("".join(left[page][i] for i in spots)).find(bare)
        if bare and at >= 0:
            start, end = spots[at], spots[at + len(bare) - 1] + 1
            got = left[page][start:end]
            left[page] = left[page][:start] + " \n " + left[page][end:]
            return "spacing", got
        return None, ""

    rows = [r for r in brief.get("exact_text") or [] if squash(r.get("text", ""))]
    for row in sorted(rows, key=lambda r: -len(squash(r["text"]))):
        want, page = squash(row["text"]), int(row.get("page") or 1)
        rule = got = None
        for n in [page] + [m for m in sorted(left) if m != page]:
            if n in left:
                rule, got = find(want, n)
                if rule:
                    if n != page:
                        add("warn", "wrong_page", n, f"{want!r} was planned for page {page}")
                    break
        if rule == "letters_lost":
            add("fail", "turkish_letters_lost", page, f"{want!r} appears as {got!r}")
        elif rule == "spacing":
            add("warn", "check_spacing", page, f"{want!r} was read as {got!r}: a dropped line break or a missing space, look at the page")
        elif rule == "latin_case" and turkish:
            add("warn", "check_dotted_i", page, f"{want!r} appears as {got!r}: is I/İ right?")
        elif rule is None:
            ratio, part = closest(want, left.get(page, ""))
            if ratio >= .7:
                add("fail", "altered", page, f"{want!r} appears as {part!r}")
                left[page] = left[page].replace(part, " \n ", 1)
            else:
                add("fail", "missing", page, repr(want))
    for n, text in sorted(pages.items()):
        if BROKEN.search(text):
            add("fail", "broken_character", n, "box or garbled character in the text itself")
        if PLACEHOLDER.search(text):
            add("fail", "placeholder", n, "template placeholder text is still there")
        if not text:
            add("fail", "empty_page", n, "page has no text")
        for extra in (squash(x) for x in left[n].split("\n")):
            if re.search(r"\w", extra):
                add("warn", "extra_text", n, f"{extra[:120]!r} is not in the brief: remove it or confirm it")
    wanted = int(brief.get("pages") or 1)
    if len(pages) != wanted:
        add("fail", "page_count", 0, f"{len(pages)} pages, {wanted} expected")
    levels = {f["level"] for f in findings}
    return {"status": "fail" if "fail" in levels else "warn" if levels else "ok", "checked": len(rows), "findings": findings}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--brief", type=Path)
    p.add_argument("--design", type=Path)
    p.add_argument("--pdf", type=Path, help="read the text from an exported PDF instead of --design")
    p.add_argument("--write", type=Path, help="with --pdf: save the text that was read as .toon or .json")
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    try:
        if a.selftest:
            brief = {"pages": 1, "exact_text": [{"page": 1, "text": "Yaz okulu kayıtları başladı"}]}
            good = verify(brief, {"pages": [{"page": 1, "text": "Yaz okulu\nkayıtları başladı"}]})
            bad = verify(brief, {"pages": [{"page": 1, "text": "Yaz okulu kayitlari basladi"}]})
            fine = good["status"] == "ok" and bad["findings"][0]["rule"] == "turkish_letters_lost"
            print(json.dumps({"status": "ok" if fine else "fail"}))
            return 0 if fine else 1
        if not a.brief or bool(a.design) == bool(a.pdf) or (a.write and not a.pdf):
            p.error("give --brief and either --design or --pdf; --write goes with --pdf")
        tools = _brief_tools()
        design = read_pdf(a.pdf) if a.pdf else tools.read_data(a.design)
        res = {**verify(tools.read_data(a.brief), design), "source": "pdf" if a.pdf else "record"}
        if a.write:
            save(design, a.write, tools)
            res["written"] = a.write.name
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as error:
        res = {"status": "fail", "error": f"{type(error).__name__}: {error}"}
    print(json.dumps(res, ensure_ascii=True))
    return 1 if res["status"] == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
