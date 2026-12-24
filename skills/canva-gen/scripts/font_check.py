"""Check that fonts cover the Turkish alphabet before they are named in a Canva brief.

Three sources, stdlib only: the measured table in references/turkish-fonts.toon (offline, default),
--online (downloads a subset from Google Fonts and reads its cmap) and --file (reads a local TTF/OTF).
A font is cheapest to change before the design exists; not every host lets the edit tool set a font later.
`in_canva` says whether the edit tool's font finder has already returned the font by its exact name.
"""
import argparse
import csv
import json
import re
import struct
import urllib.parse
import urllib.request
from pathlib import Path

LETTERS = "ğĞşŞıİçÇöÖüÜ"
TABLE = Path(__file__).resolve().parents[1] / "references" / "turkish-fonts.toon"


def load_table(path=TABLE):
    """Read the tabular sections of a TOON file: {section: [row dict, ...]}."""
    out, name, cols = {}, None, []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(\w+)\[\d+\]\{([^}]*)\}:\s*$", line)
        if m:
            name, cols = m.group(1), m.group(2).split(",")
            out[name] = []
        elif name and line.startswith("  ") and line.strip():
            out[name].append(dict(zip(cols, next(csv.reader([line.strip()])))))
        else:
            name = None
    return out


def cmap_codes(data):
    """Code points covered by a TTF/OTF (cmap formats 4 and 12)."""
    if data[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true"):
        raise ValueError("not an uncompressed TTF/OTF font")
    count = struct.unpack(">H", data[4:6])[0]
    base = None
    for i in range(count):
        tag, _, offset, _ = struct.unpack(">4sIII", data[12 + i * 16:28 + i * 16])
        if tag == b"cmap":
            base = offset
    if base is None:
        raise ValueError("font has no cmap table")
    codes = set()
    for i in range(struct.unpack(">H", data[base + 2:base + 4])[0]):
        sub = base + struct.unpack(">HHI", data[base + 4 + i * 8:base + 12 + i * 8])[2]
        fmt = struct.unpack(">H", data[sub:sub + 2])[0]
        if fmt == 4:
            seg = struct.unpack(">H", data[sub + 6:sub + 8])[0] // 2
            def arr(at, kind="H"):
                return struct.unpack(f">{seg}{kind}", data[at:at + seg * 2])
            ends, starts = arr(sub + 14), arr(sub + 16 + seg * 2)
            deltas, ro_at = arr(sub + 16 + seg * 4, "h"), sub + 16 + seg * 6
            offsets = arr(ro_at)
            for k in range(seg):
                for c in range(starts[k], min(ends[k], 0xFFFE) + 1):
                    if offsets[k] == 0:
                        glyph = (c + deltas[k]) & 0xFFFF
                    else:
                        at = ro_at + k * 2 + offsets[k] + (c - starts[k]) * 2
                        glyph = struct.unpack(">H", data[at:at + 2])[0] if at + 2 <= len(data) else 0
                    if glyph:
                        codes.add(c)
        elif fmt == 12:
            for g in range(struct.unpack(">I", data[sub + 12:sub + 16])[0]):
                a, b, _ = struct.unpack(">III", data[sub + 16 + g * 12:sub + 28 + g * 12])
                codes.update(range(a, b + 1))
    return codes


def missing(codes, letters=LETTERS):
    return "".join(c for c in letters if ord(c) not in codes)


def online(font, letters=LETTERS):
    url = "https://fonts.googleapis.com/css2?" + urllib.parse.urlencode({"family": font, "text": letters + "abc"})
    req = urllib.request.Request(url, headers={"User-Agent": "curl/8"})
    css = urllib.request.urlopen(req, timeout=10).read().decode()
    src = re.search(r"url\((https://[^)]+)\)", css)
    if not src:
        raise ValueError("no font file in the Google Fonts answer")
    return missing(cmap_codes(urllib.request.urlopen(src.group(1), timeout=10).read()), letters)


def in_canva(font, table):
    key = font.strip().casefold()
    hits = [row["result"] for row in table.get("finder", []) if row["font"].casefold() == key]
    return hits[0] if hits else "not_tried"


def check(font, table, use_online=False):
    return {**_verdict(font, table, use_online), "in_canva": in_canva(font, table)}


def _verdict(font, table, use_online):
    key = font.strip().casefold()
    for row in table.get("safe", []):
        if row["font"].casefold() == key:
            return {"font": row["font"], "verdict": "safe", "missing": "", "lira": row.get("lira") == "yes", "source": "table"}
    for row in table.get("unsafe", []):
        if row["font"].casefold() == key:
            return {"font": row["font"], "verdict": "unsafe", "missing": row["missing"], "use_instead": row["use_instead"], "source": "table"}
    if use_online:
        try:
            gone = online(font)
            return {"font": font, "verdict": "unsafe" if gone else "safe", "missing": gone, "source": "google-fonts"}
        except Exception as error:  # network or unknown family: stay honest, not "safe"
            return {"font": font, "verdict": "unknown", "missing": "", "source": f"google-fonts: {type(error).__name__}"}
    return {"font": font, "verdict": "unknown", "missing": "", "source": "not in table"}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--font", action="append", default=[], help="font family name; repeatable")
    p.add_argument("--file", type=Path, help="local .ttf/.otf file, e.g. before a Brand Kit upload")
    p.add_argument("--online", action="store_true", help="look up fonts that are not in the table on Google Fonts")
    p.add_argument("--list", action="store_true", help="print the measured safe fonts")
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    try:
        table = load_table()
        if a.selftest:
            ok = check("Montserrat", table)["verdict"] == "safe" and check("lilita one", table)["verdict"] == "unsafe" \
                and check("No Such Font", table)["verdict"] == "unknown"
            print(json.dumps({"status": "ok" if ok else "fail"}))
            return 0 if ok else 1
        if a.list:
            print(json.dumps({"status": "ok", "fonts": table["safe"]}, ensure_ascii=True))
            return 0
        rows = [check(f, table, a.online) for f in a.font]
        if a.file:
            gone = missing(cmap_codes(a.file.read_bytes()))
            rows.append({"font": a.file.name, "verdict": "unsafe" if gone else "safe", "missing": gone, "source": "file"})
        if not rows:
            p.error("give --font, --file or --list")
        verdicts = {r["verdict"] for r in rows}
        status = "fail" if "unsafe" in verdicts else "warn" if "unknown" in verdicts else "ok"
        res = {"status": status, "fonts": rows}
        if "unknown" in verdicts:
            res["next"] = "Try --online; if still unknown, place 'ğĞşŞıİçÇöÖüÜ' in the design and look at the rendered page."
        print(json.dumps(res, ensure_ascii=True))
        return 1 if status == "fail" else 0
    except (OSError, ValueError, KeyError, struct.error) as error:
        print(json.dumps({"status": "fail", "error": str(error)}, ensure_ascii=False))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
