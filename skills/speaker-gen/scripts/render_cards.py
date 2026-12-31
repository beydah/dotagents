#!/usr/bin/env python3
"""Draw the cover and the animated end card of a speaker video from one data file (card.json, written by speaker_build.py).

  render_cards.py designs --json                                    the designs, what each needs, what it looks like
  render_cards.py cover card.json --design split --out cover.jpg    1080x1920 JPEG + crop checks (1:1 and 3:4)
  render_cards.py sheet card.json --out sheet.png                   every cover design that fits this material, side by side
  render_cards.py stills card.json --design ticket --out s.png      key moments of the end card, for a look before rendering
  render_cards.py end card.json --design ticket --frames DIR        all frames; exposures per frame follow the measured motion
  render_cards.py --selftest

The pages live in designs/. Text shrinks until it fits and colours are adjusted until they are readable; what still does not fit is
listed in `problems`, and a cover with a problem has status `fail`."""
import argparse
import io
import json
import math
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
DESIGNS = HERE / "designs"
W, H, FPS = 1080, 1920, 30
SQUARE = (420, 1500)          # the 1:1 crop of a 9:16 cover; the 3:4 crop of the profile grid is 240-1680
SAFE = (24, 438, 1056, 1476)  # boxes of text and logos (glyphs sit a little inside their box)
FACE_SAFE = (0, 425, 1080, 1490)
SHUTTER = 1 / 60              # open half of the frame time, like a film camera
ARGS = ["--force-color-profile=srgb", "--allow-file-access-from-files"]


def designs() -> list[dict]:
    out = []
    for f in sorted(DESIGNS.glob("*-*.html")):
        t = f.read_text(encoding="utf-8")
        kind, name = f.stem.split("-", 1)
        need = re.search(r'name="design" content="(\w+)"', t)
        out.append(dict(kind=kind, name=name, needs=need.group(1) if need else "", look=re.search(r"<title>(.*?)</title>", t).group(1)))
    return out


def fits(design: dict, card: dict) -> bool:
    c = card.get("cover", {})
    return {"cutout": bool(c.get("person")), "photo": bool(c.get("photo")), "either": bool(c.get("person") or c.get("photo"))}.get(design["needs"], True)


def exposures(px: float) -> int:
    """How many exposures a frame needs so that a part moving `px` pixels while the shutter is open looks smooth, not like steps."""
    return 1 if px < 1.5 else max(2, min(14, math.ceil(px / 9) + 1))


def outside(boxes: list, safe=SAFE) -> list:
    return [b for b in boxes if b[1] < safe[0] or b[2] < safe[1] or b[3] > safe[2] or b[4] > safe[3]]


def open_page(p, kind: str, name: str, card: dict):
    f = DESIGNS / f"{kind}-{name}.html"
    if not f.is_file():
        raise SystemExit(f"unknown {kind} design: {name}")
    b = p.chromium.launch(args=ARGS)
    s = b.new_page(viewport={"width": W, "height": H})
    errors: list[str] = []
    s.on("pageerror", lambda e: errors.append(str(e)))
    s.add_init_script("window.CARD=" + json.dumps(card, ensure_ascii=False))
    s.goto(f.as_uri())
    if errors:
        raise SystemExit(f"{f.name}: {errors[0]}")
    return b, s, s.evaluate("ready()")


def cover(card: dict, name: str, out: Path) -> dict:
    from PIL import Image
    from playwright.sync_api import sync_playwright
    out.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b, s, problems = open_page(p, "cover", name, card)
        s.wait_for_timeout(120)
        s.screenshot(path=str(out), type="jpeg", quality=94)
        boxes = s.evaluate("""[...document.querySelectorAll('h1,h2,.extra,.name,.lines,.mark,.logo')].map(e=>{const g=document.createRange();g.selectNodeContents(e);
          const q=e.getBoundingClientRect(),r=e.textContent.trim()?g.getBoundingClientRect():q;return [e.className||e.tagName,r.left,q.top,r.right,q.bottom].map(x=>x.toFixed?Math.round(x):x)})""")
        face, place = s.evaluate("window.FACE"), s.evaluate("window.PLACE")
        b.close()
    problems += [f"{x[0]} leaves the square crop: {x[1:]}" for x in outside(boxes)]
    if face:
        if face[1] < FACE_SAFE[1] or face[3] > FACE_SAFE[3] or face[0] < 0 or face[2] > W:
            problems.append(f"face leaves the square crop: {[round(v) for v in face]}")
        for x in boxes:
            ox, oy = min(x[3], face[2]) - max(x[1], face[0]), min(x[4], face[3]) - max(x[2], face[1])
            if ox > 8 and oy > 8 and ox * oy > .04 * (face[2] - face[0]) * (face[3] - face[1]):
                problems.append(f"{x[0]} covers the face")
    im = Image.open(out)
    crop = out.with_name(out.stem + "-1x1.jpg")
    im.crop((0, SQUARE[0], W, SQUARE[1])).save(crop, quality=92)
    return dict(status="fail" if problems else "ok", design=name, out=str(out), square=str(crop), place=[round(v, 3) for v in place],
                face=[round(v) for v in face] if face else None, problems=problems)


def sheet(card: dict, out: Path) -> dict:
    from PIL import Image, ImageDraw
    rows = [d for d in designs() if d["kind"] == "cover" and fits(d, card)]
    o = Image.new("RGB", (len(rows) * 370, 690), "#e5e7eb")
    res = []
    for i, d in enumerate(rows):
        r = cover(card, d["name"], out.with_name(f"{out.stem}-{d['name']}.jpg"))
        res.append(dict(design=d["name"], problems=r["problems"]))
        o.paste(Image.open(r["out"]).resize((360, 640)), (i * 370 + 5, 45))
        ImageDraw.Draw(o).text((i * 370 + 12, 14), d["name"] + ("" if not r["problems"] else "  !"), fill="#111")
        ImageDraw.Draw(o).rectangle((i * 370 + 5, 45 + 140, i * 370 + 364, 45 + 500), outline="#ff0040")
    o.save(out)
    return dict(status="ok", out=str(out), designs=res)


# --- end card ---------------------------------------------------------------------------------------------------------------------
_P: dict = {}


def shot(s, card: dict, t: float):
    from PIL import Image
    photos = card.get("photos") or []
    if photos:
        i = min(len(photos) - 1, int(max(0, t) * FPS + 1e-6))
        if _P.get("photo") != i:
            s.evaluate("x=>photo(x)", photos[i])
            _P["photo"] = i
    s.evaluate("t=>{frame(t)}", t)                                     # the screenshot itself waits for the new picture
    return Image.open(io.BytesIO(s.screenshot(type="jpeg", quality=100))).convert("RGB")


def stills(card: dict, name: str, out: Path, times=(.3, 1.9, 2.6, 3.7, 5.2, 8)) -> dict:
    from PIL import Image
    from playwright.sync_api import sync_playwright
    _P.clear()
    o = Image.new("RGB", (370 * len(times), 640), "#111")
    with sync_playwright() as p:
        b, s, problems = open_page(p, "end", name, card)
        for i, t in enumerate(times):
            o.paste(shot(s, card, t).resize((360, 640)), (370 * i, 0))
        b.close()
    out.parent.mkdir(parents=True, exist_ok=True)
    o.save(out)
    return dict(status="fail" if problems else "ok", design=name, out=str(out), problems=problems)


def free_memory_gb() -> float:
    try:
        if os.name == "nt":
            import ctypes

            class M(ctypes.Structure):
                _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ("total", "free", "a", "b", "c", "d", "e")]
            m = M()
            m.size = ctypes.sizeof(M)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return m.free / 2**30
        return int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text()).group(1)) / 2**20
    except (OSError, AttributeError):
        return 4.0


def browsers(free: float | None = None, cpus: int | None = None) -> int:
    """How many browsers may draw at once: half the processors, at most 8, and only as many as fit into the free memory."""
    free, cpus = free_memory_gb() if free is None else free, cpus or os.cpu_count() or 4
    return max(2, min(8, cpus // 2, int(free / .65)))


def _start(card: dict, name: str) -> None:
    from playwright.sync_api import sync_playwright
    _P.clear()
    _P.update(pw=sync_playwright().start(), card=card, name=name)
    _P["b"], _P["s"], _ = open_page(_P["pw"], "end", name, card)


def _frames(job: tuple) -> int:
    """Draw the frames (number, exposures) of one piece. A browser that dies is opened again once per frame."""
    import numpy as np
    from PIL import Image
    from playwright.sync_api import Error
    folder, todo = job
    for n, k in todo:
        for again in (False, True):
            try:
                a = np.zeros((H, W, 3), np.uint16)
                for j in range(k):
                    np.add(a, np.asarray(shot(_P["s"], _P["card"], n / FPS + j / k * SHUTTER)), out=a, casting="unsafe")
                break
            except Error:
                if again:
                    raise
                _P.pop("photo", None)
                _P["b"], _P["s"], _ = open_page(_P["pw"], "end", _P["name"], _P["card"])
        Image.fromarray(((a + k // 2) // k).astype(np.uint8)).save(Path(folder) / f"{n:04d}.jpg", quality=97, subsampling=0)
    return len(todo)


def chunks(counts: list[int], target: int = 12) -> list[list[tuple[int, int]]]:
    """Neighbouring frames grouped to about `target` exposures each, heaviest groups first, so all browsers finish together."""
    out, cur, load = [], [], 0
    for n, k in enumerate(counts):
        cur.append((n, k))
        load += k
        if load >= target:
            out.append(cur)
            cur, load = [], 0
    if cur:
        out.append(cur)
    return sorted(out, key=lambda q: -sum(k for _, k in q))


def end(card: dict, name: str, folder: Path, seconds: float, workers: int) -> dict:
    from playwright.sync_api import sync_playwright
    t0 = time.time()
    folder.mkdir(parents=True, exist_ok=True)
    for f in folder.glob("[0-9][0-9][0-9][0-9].jpg"):
        f.unlink()
    with sync_playwright() as p:
        b, s, problems = open_page(p, "end", name, card)
        if problems:
            b.close()
            return dict(status="fail", design=name, problems=problems)
        px = s.evaluate("([n,f,d])=>[...Array(n).keys()].map(i=>motion(i/f,d))", [round(seconds * FPS), FPS, SHUTTER])
        b.close()
    counts = [exposures(v) for v in px]
    with ProcessPoolExecutor(workers, initializer=_start, initargs=(card, name)) as ex:
        done = sum(ex.map(_frames, [(str(folder), q) for q in chunks(counts)]))
    return dict(status="ok" if done == len(counts) else "error", design=name, frames=done, exposures=sum(counts), browsers=workers, fastest_px=round(max(px)), seconds=round(time.time() - t0, 1))


def selftest() -> dict:
    d = designs()
    ends, covers = [x["name"] for x in d if x["kind"] == "end"], [x for x in d if x["kind"] == "cover"]
    q = chunks([1, 1, 16, 2, 9, 1])
    ok = len(ends) == 6 and len(covers) == 6 and all(x["needs"] in ("cutout", "photo", "either") for x in covers) \
        and exposures(0) == 1 and exposures(400) == 14 and browsers(16, 16) == 8 and browsers(2.7, 16) == 4 and browsers(.5, 16) == 2 and exposures(6) == 2 and sorted(n for c in q for n, _ in c) == list(range(6)) \
        and outside([["h1", 60, 400, 500, 600], ["ok", 60, 470, 500, 600]]) == [["h1", 60, 400, 500, 600]] \
        and not fits(dict(needs="cutout"), dict(cover=dict(photo=1))) and fits(dict(needs="either"), dict(cover=dict(photo=1)))
    return dict(status="ok" if ok else "error", designs=len(d))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    for n in ("designs", "cover", "sheet", "stills", "end"):
        s = sub.add_parser(n)
        s.add_argument("--json", action="store_true")
        if n != "designs":
            s.add_argument("card", type=Path)
        if n in ("cover", "stills", "end"):
            s.add_argument("--design", required=True)
        if n in ("cover", "sheet", "stills"):
            s.add_argument("--out", type=Path, required=True)
        if n == "end":
            s.add_argument("--frames", type=Path, required=True)
            s.add_argument("--seconds", type=float, default=9)
            s.add_argument("--workers", type=int, default=0, help="browsers at once; 0 = by processors and free memory")
    a = ap.parse_args(argv)
    card = json.loads(a.card.read_text(encoding="utf-8")) if getattr(a, "card", None) else None
    if a.selftest:
        r = selftest()
    elif a.cmd == "cover":
        r = cover(card, a.design, a.out)
    elif a.cmd == "sheet":
        r = sheet(card, a.out)
    elif a.cmd == "stills":
        r = stills(card, a.design, a.out)
    elif a.cmd == "end":
        r = end(card, a.design, a.frames, a.seconds, a.workers or browsers())
    else:
        r = dict(status="ok", designs=designs())
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
