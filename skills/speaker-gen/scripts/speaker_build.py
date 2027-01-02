#!/usr/bin/env python3
"""Build a finished vertical speaker video and its cover from one settings file: captions, name label, voice, cover, end card, music.

  speaker_build.py new DIR --video FILE [--brand F] [--event F]   job folder with job.toon (fill it in, then run)
  speaker_build.py frames JOB                                     candidate frames for the cover, best first (sheet + scores)
  speaker_build.py sheet JOB                                      all fitting cover designs with this person, side by side
  speaker_build.py stills JOB                                     six moments of the end card, before the long render
  speaker_build.py plan JOB                                       which steps would run, which designs and music are chosen
  speaker_build.py run JOB [JOB ...] [--steps a,b] [--force]      build; unchanged steps are skipped
  speaker_build.py light JOB [--mb 30]                            smaller copy for sending to a phone
  speaker_build.py --selftest

JOB is job.toon (fields: references/flow.toon). Steps: check, layout, captions, body, voice, cover, endcard, join, verify, deliver.
Every step remembers what it was made from, so a new title or address redraws only what shows it. Heavy steps take a lock, so two
builds on one computer wait for each other. The source video is never changed. Paths in a file are relative to that file."""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parents[1]
FOOTAGE, CLEAN = SKILLS / "video-gen/scripts/edit_footage.py", SKILLS / "voice-gen/scripts/clean.py"
sys.path.insert(0, str(HERE))
import portrait  # noqa: E402
import render_cards as rc  # noqa: E402

FPS, END = 30, 9.0
X264 = ["-c:v", "libx264", "-crf", "18", "-preset", "medium", "-r", "30", "-video_track_timescale", "15360", "-color_range", "tv",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709"]
TO_RGB = "scale=in_color_matrix=bt709:in_range=tv:flags=bicubic+accurate_rnd+full_chroma_int+full_chroma_inp,format=rgb24"
HDR = "zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
STEPS = ["check", "layout", "captions", "body", "voice", "cover", "endcard", "join", "verify", "deliver"]
CAPTION = dict(font_px=56, pad_x=36, box_h=95, line_pitch=58, radius=14, box_opacity=.82, inactive_opacity=.45, text_dy=1)


PANEL_CAPTION = dict(font_px=60, line_pitch=76, box_opacity=0)             # no box under captions that stand below a page window


class BuildError(Exception):
    pass


def codec():
    for d in (SKILLS / "welcome/scripts", *(p / "tools" for p in HERE.parents)):
        if (d / "_toon.py").is_file():
            sys.path.insert(0, str(d))
            import _toon
            return _toon
    raise BuildError("TOON codec not found: install the welcome skill next to this one")


def read(path: Path) -> dict:
    t = path.read_text(encoding="utf-8-sig")
    return json.loads(t) if path.suffix == ".json" else codec().loads(t)


def ff(*args, capture=False):
    r = subprocess.run([portrait.ffmpeg(), "-hide_banner", "-nostdin", "-loglevel", "info" if capture else "error", "-y", *map(str, args)], capture_output=True)
    err = r.stderr.decode("utf-8", "replace")
    if r.returncode and not capture:
        raise BuildError("ffmpeg: " + err[-400:])
    return err


def tool(script: Path, *args) -> dict:
    if not script.is_file():
        raise BuildError(f"needs the sibling skill {script.parents[1].name} (install it next to this one)")
    r = subprocess.run([sys.executable, str(script), *map(str, args), "--json"], capture_output=True, env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    out = r.stdout.decode("utf-8", "replace")
    try:
        return json.loads(out[out.index("{"):])
    except ValueError:
        raise BuildError(f"{script.name}: {(r.stderr.decode('utf-8', 'replace') or out)[-300:]}") from None


@contextmanager
def heavy():
    """One heavy step at a time on this computer, also across separate runs."""
    portrait.CACHE.mkdir(parents=True, exist_ok=True)
    f = open(portrait.CACHE / "build.lock", "a+")
    while True:
        try:
            if os.name == "nt":
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            time.sleep(1)
    try:
        yield
    finally:
        if os.name == "nt":
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        f.close()


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()[:16]


def stamp(path) -> str:
    """Identity of an input file: its content, or size and time for a large video."""
    p = Path(path)
    if not p.is_file():
        return "missing"
    s = p.stat()
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16] if s.st_size < 20e6 else f"{s.st_size}-{s.st_mtime_ns}"


def least_used(options: list[str], used: list[str]) -> str:
    """The option that was used longest ago (never used wins); `used` is oldest first."""
    if not options:
        raise BuildError("no design fits this material: a cut-out or a photo is needed")
    return min(options, key=lambda o: (max((i + 1 for i, u in enumerate(used) if u == o), default=0), options.index(o)))


def clean_png(path: Path) -> None:
    """Drop the colour tag ffmpeg writes into a PNG: the browser would shift the colours because of it."""
    import numpy as np
    from PIL import Image
    Image.fromarray(np.asarray(Image.open(path).convert("RGB"))).save(path)


def ass_time(t: float) -> str:
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def onsets(card: dict) -> list[float]:
    """Start of each word when only the start and the end of the sentence are known: by letter count."""
    words = f"{card['line1']} {card.get('line2') or ''}".split()
    n, k, out = sum(len(w) + 1 for w in words), 0, []
    for w in words:
        out.append(round(card["start"] + (card["spoken"] - card["start"]) * k / n, 3))
        k += len(w) + 1
    return out


def ass_scale(font: Path) -> float:
    """libass sizes a font by winAscent + winDescent, boxes are measured by the em: text drawn without this factor is too small."""
    try:
        b = Path(font).read_bytes()
        at = {b[i:i + 4]: struct.unpack(">I", b[i + 8:i + 12])[0] for i in range(12, 12 + 16 * struct.unpack(">H", b[4:6])[0], 16)}
        em = struct.unpack(">H", b[at[b"head"] + 18:at[b"head"] + 20])[0]
        k = sum(struct.unpack(">HH", b[at[b"OS/2"] + 74:at[b"OS/2"] + 78])) / em
        return k if .8 <= k <= 2 else 1.0
    except (OSError, KeyError, struct.error, ZeroDivisionError):
        return 1.0


def highlight(ass: str, words: list[str], rgb: str) -> str:
    """Give chosen words of the spoken captions another colour (places, names of programmes)."""
    c = "&H" + (rgb[5:7] + rgb[3:5] + rgb[1:3]).upper() + "&"
    for w in words:
        rx = re.compile(rf"(\}})({re.escape(w)}[.,!?…]?)(?= |$)", re.M)
        ass = "\n".join(rx.sub(rf"\1{{\\1c{c}\\2c{c}}}\2{{\\1c&HFFFFFF&\\2c&HFFFFFF&}}", x) if ",Kara," in x else x for x in ass.split("\n"))
    return ass


class Job:
    def __init__(self, path: Path):
        self.file = path.resolve()
        self.d = d = read(self.file)
        self.dir = self.file.parent
        self.brand_file, self.event_file = self.path(d.get("brand")), self.path(d.get("event"))
        self.brand = read(self.brand_file) if self.brand_file else {}
        self.event = read(self.event_file) if self.event_file else {}
        self.slug = d.get("slug") or self.dir.name
        self.end = float(d["speech_end"])
        out, work = d.get("output"), d.get("work")
        self.out = self.path(out) if out else self.dir / "output"
        self.work = self.path(work) if work else self.dir / "work"
        for p in (self.out, self.work):
            p.mkdir(parents=True, exist_ok=True)
        self.video = self.path(d["video"])
        if not self.video or not self.video.is_file():
            raise BuildError(f"video not found: {d['video']}")
        tail = f"_{d['date']}" if d.get("date") else ""
        self.mp4, self.jpg = self.out / f"{self.slug}_video{tail}.mp4", self.out / f"{self.slug}_cover{tail}.jpg"
        if self.brand.get("names"):
            self.mp4, self.jpg = (self.out / self.brand["names"][k].format(slug=self.slug, date=d.get("date", "")) for k in ("video", "cover"))
        self.state_file = self.work / "steps.json"
        self.state = json.loads(self.state_file.read_text(encoding="utf-8")) if self.state_file.is_file() else {}
        self.colors = {k: v for k, v in d["colors"].items() if v}
        self.card_file, self.ass = self.work / "card.json", self.work / "captions.ass"

    def path(self, value, base: Path | None = None):
        if not value:
            return None
        p = Path(os.path.expanduser(str(value)))
        return p if p.is_absolute() else ((base or self.dir) / p).resolve()

    def brand_path(self, value):
        return self.path(value, self.brand_file.parent) if value and self.brand_file else None

    # --- choices: automatic, always another design than the last videos
    def history(self) -> list[dict]:
        f = self.brand_path(self.brand.get("history"))
        return (read(f).get("used") or []) if f and f.is_file() else []

    def choice(self, kind: str, wanted, options: list[str]) -> str:
        if wanted and wanted != "auto":
            if wanted not in options:
                raise BuildError(f"{kind} '{wanted}' does not fit; possible: {', '.join(options)}")
            return wanted
        rows = self.history()
        mine = next((r[kind] for r in rows if r["job"] == self.slug and r.get(kind) in options), None)
        return mine or least_used(options, [r.get(kind) for r in rows if r["job"] != self.slug])

    def remember(self, **new) -> None:
        f = self.brand_path(self.brand.get("history"))
        if not f:
            return
        rows = self.history()
        row = next((r for r in rows if r["job"] == self.slug), None)
        if row is None:
            rows.append(row := dict(job=self.slug, date=date.today().isoformat(), cover="", endcard="", music=""))
        row.update(new)
        codec().dump(dict(used=rows), f)

    @property
    def has_end(self) -> bool:
        return bool(self.event) and (self.d.get("endcard") or {}).get("design") != "none"

    @property
    def music(self) -> dict | None:
        rows = self.brand.get("music") or []
        if not self.has_end or not rows:
            return None
        name = self.choice("music", (self.d.get("endcard") or {}).get("music"), [r["name"] for r in rows])
        return next(r for r in rows if r["name"] == name)

    @property
    def end_design(self) -> str:
        return self.choice("endcard", (self.d.get("endcard") or {}).get("design"), [x["name"] for x in rc.designs() if x["kind"] == "end"])

    # --- picture chain of the source
    def source(self) -> dict:
        if "source" not in self.state or self.state["source"].get("stamp") != stamp(self.video):
            err = ff("-i", self.video, capture=True)
            m = re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", err)
            w, h = int(m.group(1)), int(m.group(2))
            if re.search(r"rotation of -?90|rotation of -?270", err):
                w, h = h, w
            self.state["source"] = dict(stamp=stamp(self.video), width=w, height=h, hdr=bool(re.search(r"arib-std-b67|smpte2084", err)), sound=" Audio:" in err)
            self.save()
        return self.state["source"]

    @property
    def panel(self) -> bool:
        s = self.source()
        return self.d.get("layout") == "panel" or (self.d.get("layout") in (None, "", "auto") and s["width"] > s["height"] and not self.d.get("filter"))

    def filter(self) -> str:
        """ffmpeg chain from the source to the 1080x1920 yuv420p picture."""
        s = self.source()
        pre = f"fps={FPS}," + (HDR + "," if s["hdr"] else "")
        if self.d.get("filter"):
            f = self.d["filter"]
            return f if f"fps={FPS}" in f else f"fps={FPS},{f}"
        if self.panel:
            x, y, w, h = self.state["window"]
            win = str(self.work / "frame.png").replace("\\", "/").replace(":", "\\:")
            return f"{pre}crop={w}:{h}:{x}:{y},scale=936:960:flags=lanczos,pad=1080:1920:72:392,setsar=1,format=yuv420p[g];movie='{win}'[f];[g][f]overlay=format=auto,format=yuv420p"
        return f"{pre}scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,setsar=1,format=yuv420p"

    def save(self) -> None:
        self.state_file.write_text(json.dumps(self.state, ensure_ascii=False, indent=1), encoding="utf-8")

    def frame(self, t: float, out: Path, chain: str | None = None, n: int = 1) -> None:
        ff("-ss", f"{t:.4f}", "-i", self.video, "-filter_complex", f"[0:v]{chain or self.filter()},tpad=stop_mode=clone:stop_duration=1,{TO_RGB}[o]", "-map", "[o]", "-frames:v", n, out)

    # --- steps: each returns (inputs, outputs, action)
    def step_layout(self):
        def do():
            s = self.source()
            if not self.panel:
                return "vertical source" + (", HDR converted to SDR" if s["hdr"] else "")
            if self.d.get("window"):
                win = [int(v) for v in self.d["window"]]
            else:
                f = self.work / "source.png"
                ff("-ss", min(1.0, self.end / 2), "-i", self.video, "-frames:v", 1, f)
                r = portrait.face_box(f)
                x0, y0, x1, y1 = r.get("face") or [s["width"] * .4, s["height"] * .25, s["width"] * .6, s["height"] * .6]
                h = min(s["height"], (y1 - y0) * 2.7)
                w = min(s["width"], h * 936 / 960)
                h = w * 960 / 936
                win = [int(max(0, min(s["width"] - w, (x0 + x1) / 2 - w / 2))), int(max(0, min(s["height"] - h, (y0 + y1) / 2 - h * .46))), int(w) // 2 * 2, int(h) // 2 * 2]
            self.state["window"] = win
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                b, page, _ = rc.open_page(p, "frame", "panel", dict(colors=self.colors))
                page.screenshot(path=str(self.work / "frame.png"), omit_background=True)
                b.close()
            return f"landscape source in a page window {win}"
        return dict(v=stamp(self.video), layout=self.d.get("layout"), window=self.d.get("window"), colors=self.colors, page=stamp(rc.DESIGNS / "frame-panel.html")), [self.work / "frame.png"] if self.panel else [], do

    def font(self) -> dict:
        f = self.brand_path(self.brand.get("caption_font"))
        if f and f.is_file():
            return dict(file=f, name=self.brand.get("caption_font_name") or f.stem)
        f = next((p for p in (Path("C:/Windows/Fonts/arialbd.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"), Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf")) if p.is_file()), None)
        if not f:
            raise BuildError("no caption font: set caption_font in the brand file")
        return dict(file=f, name="DejaVu Sans" if "DejaVu" in f.name else "Arial")

    def label(self) -> list[tuple]:
        if self.d["captions"].get("label") is False:                      # the clip already shows its own name label
            return []
        return [(k, v) for k, v in (("name", self.d["name"]), ("org", self.d["org"]), ("role", self.d.get("role"))) if v]

    def step_captions(self):
        cards, c = self.d["captions"]["cards"], self.d["captions"]
        style = {**CAPTION, **(self.brand.get("caption_style") or {})}
        if self.panel:
            style.update(PANEL_CAPTION)
        fnt, main = self.font(), self.colors["main"].lstrip("#")
        k_font = ass_scale(fnt["file"])
        kara = round(style["font_px"] * k_font, 1)

        def do():
            from PIL import ImageFont
            size = lambda px: ImageFont.truetype(str(fnt["file"]), px)
            ev = [dict(start=x["start"], end=x["end"], lines=[v for v in (x["line1"], x.get("line2")) if v], onsets=onsets(x), bottom=c.get("bottom") or (1484 + style["box_h"] / 2 + (style["line_pitch"] / 2 if x.get("line2") else 0) if self.panel else 1480), center_x=540) for x in cards]
            spec = dict(play_res=[1080, 1920], font_file=str(fnt["file"]), font_name=fnt["name"], box_rgb=main, **style, events=ev)
            f = self.work / "captions.json"
            f.write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
            r = tool(FOOTAGE, "karaoke", f, "--out", self.ass)
            if r.get("status") not in ("ok", "warn"):
                raise BuildError(f"captions: {r}")
            srt = lambda t: f"{int(t // 3600):02d}:{int(t % 3600 // 60):02d}:{t % 60:06.3f}".replace(".", ",")
            (self.out / f"{self.slug}.srt").write_text("\n".join(f"{i}\n{srt(x['start'])} --> {srt(x['end'])}\n" + "\n".join(e["lines"]) + "\n" for i, (x, e) in enumerate(zip(cards, ev), 1)), encoding="utf-8", newline="\n")
            bgr = lambda h: (h[4:] + h[2:4] + h[:2]).upper()
            t = highlight(self.ass.read_text(encoding="utf-8-sig"), c.get("highlight") or [], self.colors.get("third") or "#FFD98A")
            t = re.sub(r"(?m)^(Style: Kara,[^,]*),[^,]*", rf"\g<1>,{kara}", t)
            st, rows = "", ""
            at = c.get("label_at") or [60, 180]
            if self.panel:
                look = dict(name=(56, main, 230), org=(35, self.colors["accent"].lstrip("#"), 292), role=(31, main, 343))
            else:
                look = dict(name=(50, "", 180), org=(34, "", 260), role=(34, "", 320))
            for i, (k, text) in enumerate(self.label()):
                px, col, y = look[k]
                while size(px).getlength(text) > (700 if self.panel else 900) and px > 24:
                    px -= 1
                if self.panel:
                    st += f"Style: {k},{fnt['name']},{px * k_font:.1f},&H00{bgr(col)},&H00{bgr(col)},&H00000000,&H00000000,{-1 if k == 'name' else 0},0,0,0,100,100,0,0,1,0,0,4,0,0,0,1\n"
                    pos = f"74,{y}"
                else:
                    box = f"&H20{bgr(main)}" if k == "name" else "&H33000000"
                    st += f"Style: {k},{fnt['name']},{px},&H00FFFFFF,&H00FFFFFF,{box},{box},{-1 if k == 'name' else 0},0,0,0,100,100,0,0,3,{14 if k == 'name' else 10},0,7,0,0,0,1\n"
                    pos = f"{at[0] - (0 if k == 'name' else 4)},{y + at[1] - 180}"
                rows += f"\nDialogue: 2,{ass_time(.4 + .2 * i)},{ass_time(self.end)},{k},,0,0,0,,{{\\fad(300,250)\\pos({pos})}}{text}"
            self.ass.write_text(t.replace("[Events]", st + "\n[Events]", 1).rstrip("\n") + rows + "\n", encoding="utf-8", newline="\n")
            lint = tool(FOOTAGE, "lint", self.out / f"{self.slug}.srt")
            return f"{len(ev)} captions, lint {lint.get('status')}"
        return dict(cards=cards, bottom=c.get("bottom"), highlight=c.get("highlight"), third=self.colors.get("third") if c.get("highlight") else "", label=self.label(), at=c.get("label_at"), main=main, accent=self.colors["accent"], font=stamp(fnt["file"]), size=kara, style=style, end=self.end, panel=self.panel), [self.ass], do

    def step_body(self):
        def do():
            raw, fonts = self.work / "body.raw.mp4", str(self.font()["file"].parent).replace("\\", "/").replace(":", "\\:")
            ass = str(self.ass).replace("\\", "/").replace(":", "\\:")
            with heavy():
                ff("-i", self.video, "-filter_complex", f"[0:v]{self.filter()},ass='{ass}':fontsdir='{fonts}',format=yuv420p[o]", "-map", "[o]", "-an", "-frames:v", round(self.end * FPS), *X264, raw)
            ff("-display_rotation:v:0", 0, "-i", raw, "-map", "0:v", "-c", "copy", self.work / "body.mp4")     # a phone's rotation mark must not survive
            raw.unlink()
            return f"{self.end:.2f} s"
        return dict(v=stamp(self.video), f=self.filter(), page=stamp(self.work / "frame.png") if self.panel else "", ass=stamp(self.ass), end=self.end), [self.work / "body.mp4"], do

    def step_voice(self):
        out = self.work / "voice.wav"

        def do():
            raw = self.work / "voice.raw.wav"
            if not self.source()["sound"]:
                raise BuildError("the source video has no sound")
            # measured before any silence is added: added silence makes the room noise look like nothing
            ff("-i", self.video, "-map", "0:a:0", "-af", f"aresample=48000,aformat=channel_layouts=stereo,afade=t=out:st={self.end - .1}:d=0.55,atrim=0:{self.end + .45}", raw)
            r = tool(CLEAN, "run", raw, "--cuts", "", "--out", out, "--lufs", "-14")
            if not out.is_file():
                raise BuildError(f"voice: {str(r)[:300]}")
            return f"speech at {r.get('lufs', r.get('after', {}).get('lufs', '-14'))} LUFS"
        return dict(v=stamp(self.video), end=self.end, tool=stamp(CLEAN)), [out], do

    # --- cards
    def base_card(self) -> dict:
        uri = lambda p: p.as_uri() if p else ""
        logo = self.brand_path((self.brand.get("logos") or {}).get("main"))
        mark = self.brand_path((self.brand.get("logos") or {}).get("second"))
        return dict(colors=self.colors, logo=uri(logo), mark=uri(mark), background=uri(self.path((self.d.get("cover") or {}).get("background"))))

    def end_card(self) -> dict:
        e, m = self.event, self.music or {}
        c = dict(self.base_card(), **{k: e[k] for k in ("heading", "city", "date", "time", "venue", "address", "footer")}, day=str(e["day"]))
        if m.get("city"):
            c["beats"] = [m[k] for k in ("city", "date", "place", "logo")]
        if (self.d.get("endcard") or {}).get("origin"):
            c["origin"] = self.d["endcard"]["origin"]
        return c

    def cover_frame(self) -> int:
        f = (self.d.get("cover") or {}).get("frame")
        if f in (None, "", "auto"):
            r = self.state.get("frames") or self.frames()
            f = r["best"][0]["frame"]
        return int(f)

    def frames(self) -> dict:
        r = portrait.pick(self.video, self.work / "frames", self.path((self.d.get("captions") or {}).get("words")), self.filter() if not self.panel else "")
        if r["status"] != "ok":
            raise BuildError(r["error"])
        self.state["frames"] = r
        self.save()
        return r

    def cover_card(self) -> dict:
        c, s = self.d.get("cover") or {}, self.work / "cover-frame.png"
        k = dict(title=c.get("title") or [self.d["org"]], name=self.d["name"], lines=(self.event.get("cover_lines") or [self.d.get("role") or ""]))
        for f in ("place", "title_px"):
            if c.get(f):
                k[f] = c[f]
        if c.get("photo"):
            shutil.copy(self.path(c["photo"]), s)
        else:
            t = self.cover_frame() / FPS
            chain = f"fps={FPS}" + ("," + HDR if self.source()["hdr"] else "") + ",format=yuv420p" if self.panel else None
            self.frame(t, s, chain)
        clean_png(s)
        from PIL import Image
        face = portrait.face_box(s).get("face")
        if not c.get("photo") and c.get("light") is not False:
            portrait.polish(s, float(c.get("gamma") or .88), face)
        k["photo"] = dict(src=s.as_uri(), size=list(Image.open(s).size), face=face)
        cut = self.path(c.get("cutout")) if c.get("cutout") not in (None, "", "auto", "none") else self.work / "person.png"
        if c.get("cutout") != "none" and c.get("photo_only") is not True:
            r = dict(warnings=[]) if cut.name != "person.png" or cut.parent != self.work else portrait.cutout(s, cut)
            if r.get("status", "ok") == "ok" and not any("full photo" in w for w in r["warnings"]):
                a = Image.open(cut)
                k["person"] = dict(src=cut.as_uri(), size=list(a.size), face=portrait.face_box(cut).get("face") or face, box=list(a.getchannel("A").point(lambda v: 255 * (v > 127)).getbbox()))
        return dict(self.base_card(), cover=k)

    def step_cover(self):
        c = self.d.get("cover") or {}
        files = {k: stamp(self.path(c[k])) for k in ("photo", "cutout", "background") if c.get(k) and c[k] not in ("auto", "none")}

        def do():
            card = self.cover_card()
            (self.work / "cover.json").write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding="utf-8")
            name = self.choice("cover", c.get("design"), [x["name"] for x in rc.designs() if x["kind"] == "cover" and rc.fits(x, card)])
            r = rc.cover(card, name, self.work / "cover.jpg")
            if r["status"] != "ok":
                raise BuildError(f"cover {name}: {'; '.join(r['problems'])}")
            shutil.copy(self.work / "cover.jpg", self.jpg)
            self.remember(cover=name)
            return f"{name}, frame {self.cover_frame() if not c.get('photo') else 'own photo'}, 1:1 ok"
        return dict(c=c, v=stamp(self.video), f="" if self.panel else self.filter(), card=self.base_card(), name=self.d["name"], org=self.d["org"], lines=self.event.get("cover_lines"), files=files,
                    pages=[stamp(p) for p in sorted(rc.DESIGNS.glob("cover-*.html")) + [rc.DESIGNS / "shared.js", rc.DESIGNS / "shared.css"]]), [self.jpg, self.work / "cover-1x1.jpg"], do

    def write_card(self) -> str:
        """End-card data plus the last pictures of the video, which the card covers."""
        d, card = self.work / "tail", self.end_card()
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir()
        self.frame(self.end, d / "%02d.png", n=15)
        for f in d.glob("*.png"):
            clean_png(f)
        card["photos"] = [f.as_uri() for f in sorted(d.glob("*.png"))]
        self.card_file.write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding="utf-8")
        return self.end_design

    def step_endcard(self):
        out = self.work / "end.mp4"
        name = self.end_design

        def do():
            self.write_card()
            with heavy():
                r = rc.end(read(self.card_file), name, self.work / "frames-end", END, rc.browsers())
                if r["status"] != "ok":
                    raise BuildError(f"end card {name}: {r}")
                ff("-framerate", FPS, "-i", self.work / "frames-end/%04d.jpg", "-vf", "scale=in_color_matrix=bt601:in_range=pc:out_color_matrix=bt709:out_range=tv:flags=bicubic+accurate_rnd+full_chroma_int+full_chroma_inp,setsar=1,format=yuv420p", "-an", *X264, out)
            self.remember(endcard=name)
            return f"{name}, {r['exposures']} exposures, {r['seconds']} s"
        return dict(card=self.end_card(), name=name, v=stamp(self.video), f=self.filter() + TO_RGB, end=self.end, pages=[stamp(rc.DESIGNS / x) for x in (f"end-{name}.html", "shared.js", "shared.css")]), [out], do

    def step_join(self):
        m = self.music
        track = self.brand_path(m["file"]) if m else None
        parts = [self.work / "body.mp4"] + ([self.work / "end.mp4"] if self.has_end else [])

        def do():
            total = self.end + (END if self.has_end else 0)
            lst = self.work / "parts.txt"
            lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in parts), encoding="utf-8")
            a = f"[1:a]apad=whole_dur={total},atrim=0:{total}[k]"
            a += f";[2:a]aresample=48000,adelay={round((self.end - float(m.get('lead', .5))) * 1000)}:all=1[m];[k][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.84:level=0[s]" if m else ";[k]alimiter=limit=0.84:level=0[s]"
            ff("-f", "concat", "-safe", 0, "-i", lst, "-i", self.work / "voice.wav", *(["-i", track] if m else []), "-filter_complex", a, "-map", "0:v", "-map", "[s]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", self.mp4)
            if m:
                self.remember(music=m["name"])
            return f"{self.mp4.name}, {total:.1f} s, music {m['name'] if m else 'none'}"
        return dict(parts=[stamp(p) for p in parts], voice=stamp(self.work / "voice.wav"), music=stamp(track) if m else "", m=m), [self.mp4], do

    def step_check(self):
        def do():
            import speaker_check
            r = speaker_check.job_check(self)
            if r["errors"]:
                raise BuildError("settings: " + "; ".join(r["errors"]))
            self.state["warnings"] = r["warnings"]
            return "settings ok" + (f", {len(r['warnings'])} warnings" if r["warnings"] else "")
        return dict(always=time.time()), [], do

    def step_verify(self):
        def do():
            import speaker_check
            r = speaker_check.video_check(self)
            if r["status"] != "ok":
                raise BuildError("finished video: " + "; ".join(r["errors"]))
            return r["summary"]
        return dict(v=stamp(self.mp4), c=stamp(self.jpg)), [self.work / "check.jpg"], do

    def step_deliver(self):
        d = self.brand.get("deliver") or {}
        folder = self.path(d["folder"], self.brand_file.parent) / self.d["org"] if d.get("folder") else None
        targets = [] if not folder else [(self.mp4, folder / f"{self.slug}_video.mp4"), (self.jpg, folder / f"{self.slug}_cover.jpg")]
        if folder and d.get("names"):
            targets = [(self.mp4, folder / d["names"]["video"].format(slug=self.slug)), (self.jpg, folder / d["names"]["cover"].format(slug=self.slug))]
        if folder and d.get("covers"):
            targets.append((self.jpg, folder.parent / d["covers"] / targets[1][1].name))

        def do():
            for a, b in targets:
                b.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(a, b)
            return str(folder) if folder else "no delivery folder set"
        return dict(v=stamp(self.mp4), c=stamp(self.jpg), t=[str(b) for _, b in targets]), [b for _, b in targets], do

    # --- running
    def due(self, step: str, force=False):
        key, outs, do = getattr(self, f"step_{step}")()
        k = digest(key)
        fresh = not force and self.state.get("done", {}).get(step) == k and all(p.is_file() for p in outs)
        return None if fresh else (k, do)

    def run(self, steps: list[str], force: bool) -> list[dict]:
        log: list[dict] = []

        def one(step):
            t = time.time()
            x = self.due(step, force)
            if not x:
                log.append(dict(step=step, result="unchanged"))
                return
            msg = x[1]()
            self.state.setdefault("done", {})[step] = digest(getattr(self, f"step_{step}")()[0]) if step != "check" else ""
            self.save()
            log.append(dict(step=step, result=msg, seconds=round(time.time() - t, 1)))
        want = [s for s in STEPS if s in steps and (self.has_end or s != "endcard")]
        for s in [s for s in want if s in ("check", "layout", "captions")]:
            one(s)
        side = [s for s in want if s in ("voice", "cover")]
        with ThreadPoolExecutor(2) as ex:                               # light steps run next to the encoding
            jobs = [ex.submit(one, s) for s in side]
            for s in [s for s in want if s in ("body", "endcard")]:
                one(s)
            for j in jobs:
                j.result()
        for s in [s for s in want if s in ("join", "verify", "deliver")]:
            one(s)
        return log


def new_job(folder: Path, video: Path, brand, event, slug: str = "", output: str = "", work: str = "") -> dict:
    f = folder / "job.toon"
    if f.exists():
        return dict(status="error", error=f"{f} exists already")
    folder.mkdir(parents=True, exist_ok=True)
    t = (HERE.parent / "templates/job.toon").read_text(encoding="utf-8")
    rel = lambda p: Path(os.path.relpath(Path(p).resolve(), folder.resolve())).as_posix()
    for k, v in (("video", video), ("brand", brand), ("event", event)):
        t = re.sub(rf"(?m)^{k}: .*$", lambda _: f"{k}: " + (json.dumps(rel(v), ensure_ascii=False) if v else '""'), t)
    for k, v in (("slug", slug or folder.resolve().name), ("date", f'"{time.strftime("%y%m%d")}"'), ("output", output), ("work", work)):
        t = re.sub(rf"(?m)^{k}: .*$", lambda _: f"{k}: {v}", t) if v else t
    f.write_text(t, encoding="utf-8", newline="\n")
    return dict(status="ok", job=str(f), next="fill job.toon: name, org, role, colours, speech_end and the captions; then `run`")


def light(job: Job, mb: float) -> dict:
    out = job.work / f"{job.mp4.stem}_light.mp4"
    total = job.end + (END if job.has_end else 0)
    rate = min(5500, int(mb * 8000 * .93 / total - 160))
    ff("-i", job.mp4, "-c:v", "libx264", "-crf", 23, "-preset", "slow", "-maxrate", f"{rate}k", "-bufsize", f"{rate * 2}k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out)
    size = out.stat().st_size / 1e6
    return dict(status="ok" if size <= mb else "fail", out=str(out), mb=round(size, 1))


def selftest() -> dict:
    o = onsets(dict(start=1.0, spoken=2.0, line1="Merhaba ben", line2="Ada"))
    ok = o[0] == 1.0 and o == sorted(o) and len(o) == 3 and o[-1] < 2 \
        and least_used(["a", "b", "c"], ["a", "b"]) == "c" and least_used(["a", "b"], ["a", "b"]) == "a" and least_used(["a", "b"], ["b", "a", "b"]) == "a" \
        and ass_time(61.5) == "0:01:01.50" and "&H332211&" in highlight("x,Kara,,{\\k5}Spain, {\\k5}now", ["Spain"], "#112233") and digest(dict(a=1, b=2)) == digest(dict(b=2, a=1)) != digest(dict(a=1, b=3))
    return dict(status="ok" if ok else "error")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("new")
    s.add_argument("folder", type=Path)
    s.add_argument("--video", type=Path, required=True)
    s.add_argument("--brand", type=Path)
    s.add_argument("--event", type=Path)
    s.add_argument("--slug", default="", help="short name for the files; default: name of the folder")
    s.add_argument("--output", default="", help="folder of the finished files, from the job folder; default: output")
    s.add_argument("--work", default="", help="folder of the working files, from the job folder; default: work")
    for n in ("frames", "sheet", "stills", "plan", "run", "light"):
        s = sub.add_parser(n)
        s.add_argument("job", type=Path, nargs="+" if n == "run" else None)
        if n == "run":
            s.add_argument("--steps", default=",".join(STEPS))
            s.add_argument("--force", action="store_true")
        if n == "light":
            s.add_argument("--mb", type=float, default=30)
    for s in sub.choices.values():
        s.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.selftest:
            r = selftest()
        elif a.cmd == "new":
            r = new_job(a.folder, a.video, a.brand, a.event, a.slug, a.output, a.work)
        elif a.cmd == "frames":
            r = Job(a.job).frames()
        elif a.cmd == "light":
            r = light(Job(a.job), a.mb)
        elif a.cmd == "sheet":
            j = Job(a.job)
            r = rc.sheet(j.cover_card(), j.work / "covers.png")
        elif a.cmd == "stills":
            j = Job(a.job)
            name = j.write_card()
            r = rc.stills(read(j.card_file), name, j.work / "stills.png")
        elif a.cmd == "plan":
            j = Job(a.job)
            due = [s for s in STEPS if (j.has_end or s != "endcard") and j.due(s)]
            if {"body", "voice", "endcard"} & set(due):                    # these three make the parts of the final file
                due = [s for s in STEPS if s in due or s in ("join", "verify", "deliver")]
            r = dict(status="ok", job=j.slug, will_run=due, endcard=j.end_design if j.has_end else "none", music=(j.music or {}).get("name", "none"), video=str(j.mp4), cover=str(j.jpg))
        elif a.cmd == "run":
            bad, res = 0, []
            unknown = set(a.steps.split(",")) - set(STEPS)
            if unknown:
                raise BuildError(f"unknown steps: {', '.join(sorted(unknown))}")
            for f in a.job:
                try:
                    j = Job(f)
                    res.append(dict(job=j.slug, status="ok", steps=j.run(a.steps.split(","), a.force), warnings=j.state.get("warnings", []), video=str(j.mp4), cover=str(j.jpg)))
                except (BuildError, SystemExit) as e:
                    bad += 1
                    res.append(dict(job=str(f), status="error", error=str(e)))
            r = dict(status="error" if bad else "ok", jobs=res)
        else:
            ap.print_help()
            return 0
    except (BuildError, SystemExit, KeyError) as e:
        r = dict(status="error", error=f"missing field {e}" if isinstance(e, KeyError) else str(e))
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
