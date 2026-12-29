#!/usr/bin/env python3
"""One command from brief to options: compose, play, mix, measure, retry the weak ones, write a report.

Usage:
  music_gen.py make --style warm --seconds 8.5 --out DIR [--hit 5.6] [--cuts 2.1,4.0] [--marks 4.0,8.0] [--options 3] [--seed 1] [--lufs -16]
                    [--video in.mp4 --at 40.5] [--pictures] [--json]
  music_gen.py make brief.toon --out DIR --json
  music_gen.py mux --video in.mp4 --music m.wav --at 40.5 --out out.mp4 [--under-speech] [--json]
  music_gen.py loop music.wav --bpm 120 --start 0.4 --bars 8 --out loop.wav [--json]
  music_gen.py styles [--json]
  music_gen.py --selftest [--json]

--cuts pulls the tempo toward the cuts; --marks makes the arrangement change at those seconds.
`make` writes option-N_<style>_<lead>.wav + score.json per option, credits and report.toon. With --video every option
also becomes a short preview MP4 around the music, so the user can compare on a phone. Nothing is downloaded.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROUNDS = 3


def sibling(name):
    spec = importlib.util.spec_from_file_location(f"music_gen_{name}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def ffmpeg():
    import shutil
    if exe := shutil.which("ffmpeg"):
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def one(job):
    """One option, up to three rounds: a failed measurement writes a new melody over the same plan, the best try is kept."""
    brief, out, target, pics = job; C, R, L = sibling("compose"), sibling("render"), sibling("listen"); best = None; bank = None
    for r in range(ROUNDS):
        pool = [C.make(brief | {"take": 10 * r + k}) for k in range(3)]
        s = min((q for q in pool if C.check(q)["status"] == "ok"), key=lambda q: q["melody_cost"], default=pool[0])
        bank = bank or (R.Bank(brief["seed"]) if needs_pack(s) else None)
        x, stems, info = R.render(s, target, 0, bank); m = L.measure(x, s, stems); p = L.paper(s); j = L.judge(s, m, p)
        if best is None or j["points"] > best[0]["points"]:
            best = (j, s, x, m, p, info)
        if j["verdict"] == "PASS":
            break
    j, s, x, m, p, info = best; n = brief["option"] + 1; base = Path(out) / f"option-{n}_{s['style']}_{s['lead']}"
    R.write(f"{base}.wav", x); Path(f"{base}.score.json").write_text(json.dumps(s), encoding="utf-8")
    if pics:
        L.picture(x, s, f"{base}.png")
    return {"option": n, "wav": f"{base}.wav", "score": f"{base}.score.json", "picture": f"{base}.png" if pics else None, "points": j["points"], "verdict": j["verdict"], "problems": j["problems"],
            "bpm": s["bpm"], "key": NAMES[s["key"]] + (" major" if s["mode"] == "major" else " minor"), "lead": s["lead"], "figure": s["figure"], "chords": " ".join(c["sym"] for c in s["chords"]),
            "hit": s["hit"], "lufs": m["lufs"], "true_peak": m["true_peak"], "hit_offset_ms": m["hit_offset_ms"], "beats": C.beat_times(s), "sources": info["sources"], "parts": sorted(s["parts"])}


NAMES = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")


def needs_pack(score):
    return any(not p["inst"].startswith("synth-") for p in score["parts"].values())


def describe(o):
    """Timestamped words for someone who will only listen once."""
    return f"{o['key']}, {o['bpm']:.0f} bpm, melody: {o['lead']}, accompaniment: {o['figure']}; {o['chords']}; final chord at {o['hit']:.2f} s"


def make(brief, out, options=3, target=-16.0, video=None, at=None, pics=False):
    S = sibling("samples"); man = S.manifest(); st = S.status(man)
    if st["status"] != "ok":
        return {"status": "error", "errors": [f"instrument pack {st['status']}: {st.get('hint') or st.get('missing')}"]}
    out = Path(out); out.mkdir(parents=True, exist_ok=True); brief = {"seed": 1} | brief
    jobs = [(brief | {"option": i}, str(out), target, pics) for i in range(options)]
    if options == 1:
        res = [one(jobs[0])]
    else:
        with cf.ProcessPoolExecutor(min(options, 4)) as ex:
            res = list(ex.map(one, jobs))
    used = {s for o in res for s in o["sources"]}
    for o in res:
        o["words"] = describe(o)
        if video:
            o["preview"] = str(out / (Path(o["wav"]).stem + ".mp4")); preview(video, o["wav"], at or 0, brief["seconds"], o["preview"])
    rep = {"title": f"music-gen: {brief['style']}, {brief['seconds']} s", "status": "ok" if all(o["verdict"] == "PASS" for o in res) else "warn", "brief": brief,
           "options": [{k: (", ".join(map(str, v)) if isinstance(v, list) else v) for k, v in o.items() if k not in ("beats", "score", "picture")} for o in res],
           "credits": S.credits(man, used), "note": "Measured, not heard. The user picks by ear; beats for cutting are in each score.json."}
    S._toon().dump(rep, out / "report.toon")
    return {"status": rep["status"], "report": str(out / "report.toon"), "options": res, "credits": rep["credits"]}


def preview(video, wav, at, seconds, out):
    a = max(0, at - 2)
    run(["-ss", f"{a:.3f}", "-t", f"{seconds + at - a:.3f}", "-i", video, "-i", wav, "-filter_complex",
         f"[0:v]scale=720:-2,format=yuv420p[v];[1:a]adelay={int((at - a) * 1000)}:all=1[m];[0:a]aresample=48000[s];[s][m]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.84:level=0[x]",
         "-map", "[v]", "-map", "[x]", "-c:v", "libx264", "-crf", "23", "-preset", "veryfast", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{seconds + at - a:.3f}", out])


def run(args):
    r = subprocess.run([ffmpeg(), "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise ValueError("ffmpeg: " + r.stderr.strip()[-300:])


def mux(video, music, at, out, under=False):
    """Add music to a finished video. The picture is copied, the speech keeps its level; --under-speech lowers and carves the music."""
    if Path(video).resolve() == Path(out).resolve():
        raise ValueError("write to a new file: the source video is never overwritten")
    pre = "volume=-9dB,equalizer=f=2200:t=q:w=0.9:g=-4," if under else ""
    duck = "[m0][k]sidechaincompress=threshold=0.02:ratio=5:attack=12:release=350[m]" if under else "[m0]anull[m];[k]anullsink"
    run(["-i", video, "-i", music, "-filter_complex", f"[0:a]aresample=48000,asplit=2[s][k];[1:a]aresample=48000,{pre}adelay={int(at * 1000)}:all=1[m0];{duck};"
         "[s][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.80:level=0[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out])
    r = subprocess.run([ffmpeg(), "-nostdin", "-hide_banner", "-i", str(out), "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    i, p = re.findall(r"I:\s+(-?[\d.]+) LUFS", r), re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)
    return {"status": "ok", "mp4": str(out), "lufs": float(i[-1]) if i else None, "true_peak": float(p[-1]) if p else None}


def cut_loop(x, start, length, xfade=.5, sr=48000):
    """Cut [start, start + length) and fold what follows the cut into the head with an equal-power crossfade, so the
    end runs into the beginning. After htdt/godogen loop_audio.py (MIT)."""
    import numpy as np
    s, n = int(round(start * sr)), int(round(length * sr)); f = min(int(xfade * sr), n // 2)
    if s + n + f > x.shape[1]:
        raise ValueError(f"needs {(s + n + f) / sr:.2f} s of audio, the file has {x.shape[1] / sr:.2f} s: shorten the loop or start earlier")
    y, t = x[:, s:s + n].copy(), np.linspace(0, 1, f)
    y[:, :f] = x[:, s:s + f] * np.sqrt(t) + x[:, s + n:s + n + f] * np.sqrt(1 - t)
    return y


def loop(path, out, bpm=None, bars=None, length=None, start=0.0, xfade=.5):
    import numpy as np
    length = bars * 240 / bpm if bpm and bars else length
    if not length or length <= 0:
        raise ValueError("give --length, or --bpm with --bars")
    y = cut_loop(sibling("listen").decode(path, 48000, 2), start, length, xfade); sibling("render").write(out, y)
    seam = float(np.abs(y[:, 0] - y[:, -1]).max())
    return {"status": "ok", "wav": str(out), "seconds": round(y.shape[1] / 48000, 3), "seam": round(seam, 4), "seam_ok": bool(seam <= max(1.5 * np.abs(np.diff(y)).max(), .002))}


def selftest():
    fails, skipped = [], []
    try:
        import numpy as np
    except ImportError:
        return {"status": "ok", "selftest": "music_gen.py", "failures": [], "skipped": ["numpy not installed"]}
    t = np.arange(4 * 48000) / 48000; x = np.vstack([np.sin(2 * np.pi * 220 * t)] * 2) * .3
    if cut_loop(x, .5, 2.0).shape[1] != 96000:
        fails.append("loop length")
    try:
        cut_loop(x, 3, 2.0); fails.append("loop past the end accepted")
    except ValueError:
        pass
    a = [sibling("compose").make({"style": "warm", "seconds": 8, "option": i, "seed": 1, "tries": 8}) for i in range(3)]
    if len({(s["lead"], s["figure"]) for s in a}) != 3 or len({tuple(c["sym"] for c in s["chords"]) for s in a}) < 2:
        fails.append("options are not different")
    return {"status": "ok" if not fails else "fail", "selftest": "music_gen.py", "failures": fails, "skipped": skipped}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", nargs="?", choices=("make", "mux", "loop", "styles")); ap.add_argument("input", nargs="?")
    for k in ("style", "out", "video", "music", "cuts", "marks", "lead", "figure"):
        ap.add_argument(f"--{k}")
    for k in ("seconds", "hit", "bpm", "at", "length"):
        ap.add_argument(f"--{k}", type=float)
    ap.add_argument("--key", type=int, help="0 = C ... 11 = B"); ap.add_argument("--seed", type=int); ap.add_argument("--bars", type=int); ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--xfade", type=float, default=.5); ap.add_argument("--options", type=int, default=3); ap.add_argument("--lufs", type=float, default=-16.0)
    ap.add_argument("--under-speech", action="store_true"); ap.add_argument("--pictures", action="store_true"); ap.add_argument("--json", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.selftest:
            res = selftest()
        elif a.command == "styles":
            res = {"status": "ok", "styles": {k: v["use"] for k, v in sibling("compose").library()["styles"].items()}}
        elif a.command == "loop":
            res = loop(a.input, a.out, a.bpm, a.bars, a.length, a.start, a.xfade)
        elif a.command == "mux":
            res = mux(a.video, a.music, a.at or 0, a.out, a.under_speech)
        elif a.command == "make":
            b = {}
            if a.input:
                b = sibling("samples")._toon().load(Path(a.input)) if a.input.endswith(".toon") else json.loads(Path(a.input).read_text(encoding="utf-8"))
                b = {k: v for k, v in b.items() if v not in ("", None, [])}
            b |= {k: getattr(a, k) for k in ("style", "seconds", "hit", "bpm", "seed", "key", "lead", "figure") if getattr(a, k) is not None}
            for k in ("cuts", "marks"):
                if getattr(a, k):
                    b[k] = [float(c) for c in getattr(a, k).split(",")]
            if not b.get("style") or not b.get("seconds") or not a.out:
                raise ValueError("make needs --style, --seconds and --out")
            res = make(b, a.out, a.options, a.lufs, a.video, a.at, a.pictures)
        else:
            ap.error("choose make, mux, loop or styles")
    except (ValueError, KeyError, OSError, ImportError) as e:
        res = {"status": "error", "errors": [f"{type(e).__name__}: {e}"]}
    print(json.dumps(res, ensure_ascii=False) if a.json else json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["status"] in ("ok", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
