"""Check exported files and image licences before handing a Canva design over.

Input is templates/delivery.toon filled in; file paths are relative to the record's folder. Files: exists, real
type, pixel size, almost blank page, and the size and page count planned in the brief next to the record. PDFs are
measured when PyMuPDF is installed: page size, bleed, fonts, smallest text, image resolution. Licences: the rules
in references/licensing.toon. This is a checklist, not legal advice.
"""
import argparse
import importlib.util
import json
import math
import re
import struct
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = ("free", "pro", "editorial", "restricted", "own", "ai")
WEB_PIXELS = 480_000
MM = 25.4 / 72
SIGNED = re.compile(r"X-Amz-|[?&]Signature=|export-download\.canva\.com", re.I)


def image_size(data):
    """(type, width, height); size is None for PDF and unknown types."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ("png", *struct.unpack(">II", data[16:24]))
    if data[:4] == b"%PDF":
        return "pdf", None, None
    if data[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1
                continue
            mark = data[i + 1]
            if 0xC0 <= mark <= 0xCF and mark not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return "jpg", w, h
            if mark in (0xFF, 0x01) or 0xD0 <= mark <= 0xD9:
                i += 1 if mark == 0xFF else 2
                continue
            i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
        return "jpg", None, None
    return "unknown", None, None


def pdf_facts(path):
    """Measured facts per page, or None when PyMuPDF is not installed."""
    try:
        import pymupdf
    except ImportError:
        return None
    pages = []
    with pymupdf.open(path) as doc:
        for n, page in enumerate(doc, 1):
            trim, media = page.trimbox, page.mediabox
            sizes = [s["size"] for b in page.get_text("dict")["blocks"] for line in b.get("lines", [])
                     for s in line["spans"] if s["text"].strip()]
            dpi = []
            for im in page.get_image_info():
                a, b, c, e = im["transform"][:4]
                area = abs(a * e - b * c)
                if area > (10 / MM) ** 2:  # smaller than 1 cm2 is an icon
                    dpi.append(math.sqrt(im["width"] * im["height"] / area) * 72)
            pages.append({"page": n, "w_mm": round(trim.width * MM, 1), "h_mm": round(trim.height * MM, 1),
                          "bleed_mm": round((media.width - trim.width) / 2 * MM, 1),
                          "loose_fonts": sorted({f[3] for f in page.get_fonts() if f[1] == "n/a" and f[2] != "Type3"}),
                          "min_pt": round(min(sizes), 1) if sizes else None, "min_dpi": round(min(dpi)) if dpi else None})
    return pages


def check_pdf(name, pages, d):
    """Findings for one PDF; `pages` comes from pdf_facts, `d` is the delivery record (plus the brief's pages)."""
    out = []

    def add(level, rule, detail):
        out.append({"level": level, "rule": rule, "detail": f"{name}: {detail}"})

    def where(test):
        return ", ".join(str(p.get("page") or i) for i, p in enumerate(pages, 1) if test(p))

    want_w, want_h = int(d.get("width") or 0), int(d.get("height") or 0)
    sizes = {(round(p["w_mm"]), round(p["h_mm"])) for p in pages}
    if len(sizes) > 1:
        add("fail", "pdf_sizes_differ", "pages of " + " and ".join(f"{w}x{h} mm" for w, h in sorted(sizes)) + "; all pages of one job share one size")
    elif sizes and want_w and want_h and abs(pages[0]["w_mm"] / pages[0]["h_mm"] - want_w / want_h) > .01:
        add("fail", "pdf_ratio", f"page is {pages[0]['w_mm']}x{pages[0]['h_mm']} mm, planned {want_w}x{want_h} px")
    if d.get("pages") and len(pages) != int(d["pages"]):
        add("fail", "pdf_page_count", f"{len(pages)} pages, {d['pages']} planned")
    loose = sorted({f for p in pages for f in p["loose_fonts"]})
    if loose:
        add("fail", "font_not_embedded", f"{', '.join(loose)}: the printer would see another font")
    if "print" not in {str(u) for u in d.get("uses") or []}:
        return out
    soft = where(lambda p: p["min_dpi"] and p["min_dpi"] < 250)
    if soft:
        low = min(p["min_dpi"] for p in pages if p["min_dpi"])
        add("fail" if low < 150 else "warn", "low_dpi", f"an image has only {low} dpi (page {soft}): enlarge the image or show it smaller")
    tiny = where(lambda p: p["min_pt"] and p["min_pt"] < 8)
    if tiny:
        add("warn", "tiny_text", f"text of {min(p['min_pt'] for p in pages if p['min_pt'])} pt (page {tiny}): 8 pt is the floor, 9 pt or more is better")
    planned = want_w / 96 * 25.4
    if where(lambda p: p["bleed_mm"] < 2.5 and not 4 <= p["w_mm"] - planned <= 14):
        add("warn", "no_bleed", "no 3 mm bleed: switch on crop marks and bleed in the editor's download window if colour reaches the edge")
    return out


def check(d, base=Path("."), brief=None):
    findings, measured = [], []
    brief = brief or {}

    def add(level, rule, detail):
        findings.append({"level": level, "rule": rule, "detail": detail})

    if SIGNED.search(json.dumps(d)):
        add("fail", "signed_url", "the record holds a signed download link: keep the design link or a file path instead")
    want_w, want_h = int(d.get("width") or 0), int(d.get("height") or 0)
    plan_w, plan_h = int(brief.get("width") or 0), int(brief.get("height") or 0)
    if want_w and plan_w and (want_w, want_h) != (plan_w, plan_h):
        add("fail", "size_not_in_brief", f"record says {want_w}x{want_h}, the brief {plan_w}x{plan_h}: correct the design, do not split the record")
    kinds, exported = set(), set()
    for row in d.get("files") or []:
        path = Path(row["path"])
        path = path if path.is_absolute() else base / path
        if not path.is_file():
            add("fail", "file_missing", f"{row['path']}: paths are read from the record's folder")
            continue
        data = path.read_bytes()
        kind, w, h = image_size(data)
        kinds.add(kind)
        if kind in ("png", "jpg"):
            exported.add(int(row.get("page") or 1))
        if kind == "pdf":
            facts = pdf_facts(path)
            if facts is None:
                add("warn", "pdf_not_measured", f"{path.name}: install PyMuPDF (pip install pymupdf) to measure size, fonts and resolution")
            else:
                measured += [{"file": path.name, **p} for p in facts]
                findings += check_pdf(path.name, facts, {**d, "pages": brief.get("pages") or d.get("pages")})
        if kind == "unknown":
            add("fail", "file_type", f"{path.name} is not a PNG, JPG or PDF")
        if w and want_w and want_h:
            if abs(w / h - want_w / want_h) > .01:
                add("fail", "wrong_ratio", f"{path.name} is {w}x{h}, planned {want_w}x{want_h}")
            elif w < want_w:
                add("warn", "low_resolution", f"{path.name} is {w}x{h}, planned {want_w}x{want_h}")
        if kind == "png" and len(data) / (w * h) < .004:
            add("warn", "almost_blank", f"{path.name} compresses like an empty page: look at it")

    use = {str(u) for u in d.get("uses") or []}
    gone = sorted(set(range(1, int(brief.get("pages") or 1) + 1)) - exported)
    if exported and gone:
        add("warn", "page_not_exported", f"no image of page {', '.join(map(str, gone))}")
    if "print" in use and kinds and "pdf" not in kinds:
        add("warn", "print_without_pdf", "for print hand over a PDF (print quality), not only images")
    for e in d.get("elements") or []:
        name, kind = e.get("name") or "element", e.get("licence")
        if kind not in KINDS:
            add("warn", "licence_unknown", f"{name}: open it in the editor and read its licence label")
            continue
        if kind in ("own",):
            continue
        if kind == "ai" and not str(e.get("origin") or "").strip():
            add("warn", "origin_missing", f"{name}: note the tool and date it was made with; some platforms ask for an AI label")
        if kind == "pro" and "standalone" in use:
            add("fail", "pro_standalone", f"{name}: Pro content may only be used inside a design, not handed over alone")
        if kind == "pro" and "website" in use and e.get("unedited") and int(e.get("pixels") or 0) > WEB_PIXELS:
            add("fail", "pro_web_size", f"{name}: unedited Pro content online is limited to {WEB_PIXELS} pixels")
        if kind == "pro" and int(d.get("designs_using_it") or 1) > 1:
            add("warn", "one_design", f"{name}: a Pro licence covers one design; export every design from Canva itself")
        if kind == "editorial" and use & {"ad", "social", "website", "print", "resale"}:
            add("fail", "editorial_only", f"{name}: editorial content cannot promote anything")
        if kind == "restricted":
            add("warn", "restricted", f"{name}: branded or education content is not for commercial use")
        if "logo" in use:
            add("fail", "trademark", f"{name}: Canva content cannot be part of a logo or trademark")
        if "ai_training" in use:
            add("fail", "ai_training", f"{name}: Canva content cannot be used for machine learning")
        if "resale" in use:
            add("warn", "resale", f"{name}: check the resale terms; standalone and on-demand sale is not allowed")
        if "client" in use:
            add("warn", "client", f"{name}: a client hand-over needs a written agreement and covers one client")
        if kind == "free" and e.get("shows_person"):
            add("warn", "model_release", f"{name}: free photos of people usually come without a release; be careful in ads")
    levels = {f["level"] for f in findings}
    return {"status": "fail" if "fail" in levels else "warn" if levels else "ok",
            "files": len(d.get("files") or []), "elements": len(d.get("elements") or []), "pdf": measured, "findings": findings}


def sibling_brief(folder):
    for name in ("brief.toon", "brief.json"):
        if (folder / name).is_file():
            return _read(folder / name)
    return {}


def _png(path, w, h):
    rows = b"".join(b"\0" + bytes((x * y) % 251 for x in range(w * 3)) for y in range(h))
    part = lambda t, c: struct.pack(">I", len(c)) + t + c + struct.pack(">I", zlib.crc32(t + c))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b""))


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
            with tempfile.TemporaryDirectory() as tmp:
                _png(Path(tmp) / "a.png", 40, 50)
                base = {"width": 1080, "height": 1350, "files": [{"path": "a.png"}]}
                rules = {f["rule"] for f in check(base, Path(tmp))["findings"]}
                pro = check({"uses": ["standalone"], "elements": [{"name": "x", "licence": "pro"}]})
            fine = rules == {"low_resolution"} and pro["status"] == "fail"
            print(json.dumps({"status": "ok" if fine else "fail"}))
            return 0 if fine else 1
        if not a.input:
            p.error("--input is required")
        folder = a.input.resolve().parent
        res = check(_read(a.input), folder, sibling_brief(folder))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError, struct.error) as error:
        res = {"status": "fail", "error": f"{type(error).__name__}: {error}"}
    print(json.dumps(res, ensure_ascii=True))
    return 1 if res["status"] == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
