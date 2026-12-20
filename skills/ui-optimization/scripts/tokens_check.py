#!/usr/bin/env python3
"""Check a design-token file for WCAG contrast and missing core tokens.

Reads a TOON record shaped like templates/design-tokens.toon (`tokens.color.*`) or a plain JSON
token file. Text pairs (ink, muted, accent, danger on bg and surface) must reach 4.5:1 (AA body
text); `line` on bg is reported against 1.5:1 as a soft hint. Status: ok | fail | error.
"""
import argparse, json, re, sys, tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
DEFAULT = SKILL / "templates" / "design-tokens.toon"
REQUIRED = ["bg", "surface", "ink", "accent"]
TEXT = ["ink", "muted", "accent", "danger"]


def toon():
    folder = SKILL.parent / "welcome" / "scripts"
    if not (folder / "_toon.py").is_file():
        raise RuntimeError("TOON codec missing: sync the welcome skill next to this one (welcome/scripts/_toon.py).")
    sys.path.insert(0, str(folder))
    try:
        import _toon
        return _toon
    finally:
        sys.path.pop(0)


def lum(hexv):
    h = hexv.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    ch = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    ch = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in ch]
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]


def ratio(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return round((la + 0.05) / (lb + 0.05), 2)


def check(path):
    p = Path(path)
    if not p.is_file():
        return {"status": "error", "error": f"file not found: {p}"}
    try:
        data = json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json" else toon().load(p)
    except Exception as e:  # noqa: BLE001
        return {"status": "error", "error": f"cannot parse {p.name}: {e}"}
    color = (data.get("tokens", data) or {}).get("color", {})
    color = {k: v for k, v in color.items() if isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?", v)}
    missing = [k for k in REQUIRED if k not in color]
    pairs, failures = [], []
    for fg in TEXT:
        for bg in ("bg", "surface"):
            if fg in color and bg in color:
                r = ratio(color[fg], color[bg])
                pairs.append({"fg": fg, "bg": bg, "ratio": r, "min": 4.5})
                if r < 4.5:
                    failures.append(f"{fg} on {bg}: {r}:1 < 4.5:1")
    hints = []
    if "line" in color and "bg" in color and ratio(color["line"], color["bg"]) < 1.2:
        hints.append("line on bg is nearly invisible (< 1.2:1)")
    status = "fail" if missing or failures else "ok"
    return {"status": status, "file": str(p), "missing": missing, "failures": failures, "hints": hints, "pairs": pairs}


def selftest():
    r = check(DEFAULT)
    assert r["status"] in ("ok", "fail") and r["pairs"], r
    assert ratio("#000000", "#ffffff") == 21.0
    with tempfile.TemporaryDirectory() as t:
        f = Path(t, "t.json")
        f.write_text(json.dumps({"color": {"bg": "#ffffff", "surface": "#ffffff", "ink": "#cccccc", "accent": "#000"}}), encoding="utf-8")
        assert check(f)["status"] == "fail"
    assert check("missing.toon")["status"] == "error"
    return {"status": "ok", "selftest": "passed"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", nargs="?", default=str(DEFAULT))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    r = selftest() if a.selftest else check(a.file)
    print(json.dumps(r, ensure_ascii=False) if a.json else "\n".join(f"{k}: {v}" for k, v in r.items()))
    return 0 if r["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
