"""Check exported files and image licences before handing a Canva design over.

Input is templates/delivery.toon filled in. Files: exists, real type, pixel size, almost blank page. Licences:
the rules in references/licensing.toon. This is a checklist, not legal advice.
"""
import argparse
import importlib.util
import json
import struct
import tempfile
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = ("free", "pro", "editorial", "restricted", "own", "ai")
WEB_PIXELS = 480_000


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


def check(d, base=Path(".")):
    findings = []

    def add(level, rule, detail):
        findings.append({"level": level, "rule": rule, "detail": detail})

    want_w, want_h = int(d.get("width") or 0), int(d.get("height") or 0)
    for row in d.get("files") or []:
        path = Path(row["path"])
        path = path if path.is_absolute() else base / path
        if not path.is_file():
            add("fail", "file_missing", str(row["path"]))
            continue
        data = path.read_bytes()
        kind, w, h = image_size(data)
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
            "files": len(d.get("files") or []), "elements": len(d.get("elements") or []), "findings": findings}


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
        res = check(_read(a.input), a.input.resolve().parent)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError, struct.error) as error:
        res = {"status": "fail", "error": f"{type(error).__name__}: {error}"}
    print(json.dumps(res, ensure_ascii=True))
    return 1 if res["status"] == "fail" else 0


if __name__ == "__main__":
    raise SystemExit(main())
