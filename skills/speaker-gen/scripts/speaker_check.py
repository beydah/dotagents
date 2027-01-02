#!/usr/bin/env python3
"""Checks for speaker videos: the settings before rendering, the finished file after it, and a whole series against itself.

  speaker_check.py job JOB                 settings: captions (speed, width, order), label, names, event text, colours, files
  speaker_check.py video JOB               finished file: size, sound, join to the end card, black pictures, a sheet of key moments
  speaker_check.py series JOB [JOB ...]    same event text everywhere, neighbours with different designs, all covers side by side
  speaker_check.py --selftest

`errors` stop a build, `warnings` are for a person to judge. Nothing here replaces looking at check.jpg and the cover."""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

MAX_CPS, MAX_WIDTH, MIN_SECONDS = 17.0, 900, .8
JOIN_SHIFT = 2.5              # largest allowed jump of the mean colour where the end card starts (0-255)
WEAK_END = {"ve", "bir", "bu", "o", "da", "de", "ile", "için", "çok", "en", "ya", "ki", "the", "a", "an", "of", "and", "to", "in", "for", "with"}


def caption_problems(cards: list[dict], width, speech_end: float) -> tuple[list[str], list[str]]:
    err, warn = [], []
    prev = 0.0
    for i, c in enumerate(cards, 1):
        lines = [x for x in (c["line1"], c.get("line2")) if x]
        n, dur = sum(map(len, lines)) + len(lines) - 1, c["end"] - c["start"]
        if not c["start"] < c["spoken"] <= c["end"] + 1e-6:
            err.append(f"caption {i}: times must be start < spoken <= end")
            continue
        if c["start"] < prev - .001:
            err.append(f"caption {i}: starts before the previous one ends")
        prev = c["end"]
        if n / dur > MAX_CPS:
            err.append(f"caption {i}: {n / dur:.1f} characters per second, the limit is {MAX_CPS:.0f}: shorten the sentence")
        if dur < MIN_SECONDS:
            err.append(f"caption {i}: only {dur:.2f} s on screen")
        for x in lines:
            if width(x) > MAX_WIDTH:
                err.append(f"caption {i}: '{x}' is {width(x):.0f} px wide, the limit is {MAX_WIDTH}")
        if len(lines) == 2 and lines[0].split()[-1].lower().strip(",.") in WEAK_END:
            warn.append(f"caption {i}: the first line ends with the small word '{lines[0].split()[-1]}'")
        for m in re.finditer(r"(?<![\w.,:%–-])[1-9](?![\w.,:%–-])", " ".join(lines)):
            warn.append(f"caption {i}: the number {m.group()} is usually written as a word")
    if cards and cards[-1]["end"] > speech_end + .05:
        err.append(f"the last caption ends at {cards[-1]['end']} s, after speech_end {speech_end}")
    return err, warn


def text_problems(d: dict, event: dict) -> tuple[list[str], list[str]]:
    err, warn = [], []
    for k in ("name", "org", "video", "colors", "speech_end", "captions"):
        if not d.get(k):
            err.append(f"'{k}' is empty")
    for k in ("name", "org", "role"):
        if re.search(r"[<{\[]|TODO|xxx", str(d.get(k) or ""), re.I):
            err.append(f"'{k}' still holds a placeholder: {d[k]}")
    for k in ("main", "accent"):
        if not re.fullmatch(r"#[0-9A-Fa-f]{6}", str((d.get("colors") or {}).get(k, ""))):
            err.append(f"colors.{k} must be a hex colour like #1F294F")
    if not d.get("role"):
        warn.append("no role under the name: ask for it, never invent it")
    title = " ".join((d.get("cover") or {}).get("title") or [])
    if title and d.get("org") and not set(title.lower().split()) <= set(d["org"].lower().split()):
        warn.append(f"the cover title '{title}' is not part of the organisation name '{d['org']}'")
    if event:
        for k in ("heading", "city", "day", "date", "time", "venue", "address", "footer"):
            if not event.get(k):
                err.append(f"event file: '{k}' is empty")
        full = event.get("full_name")
        if full and event.get("heading") and " ".join(event["heading"]) != full:
            err.append(f"event file: heading '{' '.join(event['heading'])}' differs from full_name '{full}'")
    return err, warn


def job_check(job) -> dict:
    err, warn = text_problems(job.d, job.event)
    if not err:
        from PIL import ImageFont
        import speaker_build as sb
        f = ImageFont.truetype(str(job.font()["file"]), {"font_px": 56, **(job.brand.get("caption_style") or {}), **(sb.PANEL_CAPTION if job.panel else {})}["font_px"])
        e, w = caption_problems(job.d["captions"]["cards"], f.getlength, job.end)
        err, warn = err + e, warn + w
    for k, v in (job.brand.get("logos") or {}).items():
        if v and not job.brand_path(v).is_file():
            err.append(f"brand file: logo '{k}' not found: {v}")
    for r in job.brand.get("music") or []:
        if not job.brand_path(r["file"]).is_file():
            err.append(f"brand file: music '{r['name']}' not found: {r['file']}")
    if job.brand.get("caption_font") and not job.brand_path(job.brand["caption_font"]).is_file():
        err.append(f"brand file: caption_font not found: {job.brand['caption_font']}")
    return dict(status="error" if err else "ok", errors=err, warnings=warn)


def shift(a, b) -> float:
    """Largest change of a mean colour channel between two pictures: a jump in colour or brightness, not movement."""
    import numpy as np
    return float(np.abs(np.asarray(a, float).reshape(-1, 3).mean(0) - np.asarray(b, float).reshape(-1, 3).mean(0)).max())


def video_check(job) -> dict:
    import numpy as np
    from PIL import Image
    import speaker_build as sb
    err = []
    qa = sb.tool(sb.FOOTAGE, "qa", "--input", job.mp4, "--size", "1080x1920")
    err += [f"{c['check']}: {c.get('value', c.get('actual', ''))}" for c in qa["checks"] if not c["pass"]]
    total = job.end + (sb.END if job.has_end else 0)
    if abs((qa["probe"]["duration"] or 0) - total) > .12:
        err.append(f"length {qa['probe']['duration']} s, expected {total:.2f} s")
    times = [.1, *(job.end * k for k in (.25, .5, .75)), job.end - .05]
    if job.has_end:
        times += [job.end + k for k in (.3, 1.9, 3.7, 5.2, 8.9)]
    pics = []
    d = job.work / "check"
    d.mkdir(exist_ok=True)
    for i, t in enumerate(times):
        sb.ff("-ss", f"{t:.3f}", "-i", job.mp4, "-frames:v", 1, "-vf", "scale=270:480", d / f"{i:02d}.png")
        pics.append(Image.open(d / f"{i:02d}.png").convert("RGB"))
    dark = [f"{t:.1f} s" for t, p in zip(times, pics) if np.asarray(p).mean() < 6]
    if dark:
        err.append("black picture at " + ", ".join(dark))
    jump = 0.0
    if job.has_end:
        n = round(job.end * sb.FPS)
        sb.ff("-ss", f"{(n - 4) / sb.FPS:.4f}", "-i", job.mp4, "-frames:v", 6, "-vf", "crop=1080:160:0:0,scale=270:40", d / "join%d.png")
        j = [Image.open(d / f"join{k}.png").convert("RGB") for k in range(1, 7)]
        jump = max(shift(j[k], j[k + 1]) for k in range(5))              # only the strip above the label, which fades out here
        if jump > JOIN_SHIFT:
            err.append(f"colour jumps by {jump:.1f} where the end card starts")
    o = Image.new("RGB", (274 * len(pics), 480), "#111")
    for i, p in enumerate(pics):
        o.paste(p, (274 * i, 0))
    o.save(job.work / "check.jpg", quality=90)
    lufs = next((c.get("value", c.get("actual")) for c in qa["checks"] if "loud" in c["check"] or "lufs" in c["check"]), "")
    return dict(status="fail" if err else "ok", errors=err, sheet=str(job.work / "check.jpg"), join_shift=round(jump, 2), qa=qa["checks"],
                summary=f"{qa['probe']['duration']} s, {lufs} LUFS, join shift {jump:.1f}")


def series_problems(rows: list[dict]) -> tuple[list[str], list[str]]:
    """rows: slug, event (path), org, cover, endcard, music in delivery order."""
    err, warn = [], []
    if len({r["event"] for r in rows}) > 1:
        err.append("the jobs use different event files: " + ", ".join(sorted({str(r["event"]) for r in rows})))
    for k in ("cover", "endcard"):
        for a, b in zip(rows, rows[1:]):
            if a[k] and a[k] == b[k]:
                warn.append(f"{a['slug']} and {b['slug']} are neighbours with the same {k} design '{a[k]}'")
    return err, warn


def series_check(files: list[Path], out: Path | None) -> dict:
    from PIL import Image
    import speaker_build as sb
    jobs = [sb.Job(f) for f in files]
    rows = []
    for j in jobs:
        h = next((r for r in j.history() if r["job"] == j.slug), {})
        rows.append(dict(slug=j.slug, event=str(j.event_file), org=j.d["org"], cover=h.get("cover", ""), endcard=h.get("endcard", ""), music=h.get("music", "")))
    err, warn = series_problems(rows)
    err += [f"{j.slug}: {x}" for j in jobs for x in job_check(j)["errors"]]
    have = [j for j in jobs if j.jpg.is_file()]
    err += [f"{j.slug}: no cover yet" for j in jobs if j not in have]
    sheet = out or jobs[0].work / "series.jpg"
    o = Image.new("RGB", (len(have) * 370, 1010), "#e5e7eb")
    for i, j in enumerate(have):
        im = Image.open(j.jpg)
        o.paste(im.resize((360, 640)), (i * 370 + 5, 0))
        o.paste(im.crop((0, 420, 1080, 1500)).resize((360, 360)), (i * 370 + 5, 648))
    o.save(sheet, quality=90)
    return dict(status="fail" if err else "ok", errors=err, warnings=warn, sheet=str(sheet), jobs=rows)


def selftest() -> dict:
    good = [dict(start=0, spoken=2, end=2.2, line1="Herkese merhaba, ben", line2="Ada")]
    bad = [dict(start=0, spoken=.5, end=.5, line1="Bu cümle yarım saniyede asla okunamaz ve", line2="3 satır"), dict(start=.2, spoken=1, end=1, line1="x", line2="")]
    e1, w1 = caption_problems(good, lambda s: 10 * len(s), 3)
    e2, w2 = caption_problems(bad, lambda s: 30 * len(s), 3)
    d = dict(name="Ada", org="North School", video="a.mp4", colors=dict(main="#112233", accent="#445566"), speech_end=3, captions=dict(cards=good), role="Head", cover=dict(title=["North"]))
    ev = dict(heading=["Open", "Day"], full_name="School Open Day", city="Ankara", day=1, date=["May"], time="1", venue="x", address=["y"], footer="z")
    ok = not e1 and not w1 and any("per second" in x for x in e2) and any("previous" in x for x in e2) and any("wide" in x for x in e2) and any("number 3" in x for x in w2) and any("small word" in x for x in w2) \
        and text_problems(d, {}) == ([], []) and "differs from full_name" in text_problems(d, ev)[0][0] and text_problems(dict(d, role=""), {})[1] \
        and series_problems([dict(slug="a", event="e", cover="x", endcard="t"), dict(slug="b", event="f", cover="x", endcard="u")])[0]
    return dict(status="ok" if ok else "error")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    for n in ("job", "video", "series"):
        s = sub.add_parser(n)
        s.add_argument("job", type=Path, nargs="+" if n == "series" else None)
        s.add_argument("--json", action="store_true")
        if n == "series":
            s.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    if a.selftest or not a.cmd:
        r = selftest()
    else:
        import speaker_build as sb
        try:
            r = series_check(a.job, a.out) if a.cmd == "series" else (job_check if a.cmd == "job" else video_check)(sb.Job(a.job))
        except (sb.BuildError, KeyError) as e:
            r = dict(status="error", error=str(e))
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
