#!/usr/bin/env python3
"""Repairs words in a recording with the speaker's own sounds. The length never changes, so the lips stay in place.

  splice.py repair spec.toon --out new.wav                          rebuild the spans listed in the spec (templates/repair-spec.toon)
  splice.py patch approved.wav new.wav --span 37.7-40.9 --out v3.wav [--video in.mp4 --mux v3.mp4]
                                                                    take only these spans from new.wav; every other sample stays

An edit is a span of the recording; pieces fill it from left to right: a source piece (from, to) with a new length, pitch or level, or
`gap` (the room sound of that scene). At least one piece is `free`: it takes up the slack so the edit ends exactly on time.
Length and pitch: Praat when `parselmouth` is installed, else the built-in PSOLA. Same input, same result, every time."""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SR = 48000
AROUND = .06                                             # seconds of real sound kept on each side of a piece
SAFE_LENGTH, SAFE_PITCH = (.6, 1.7), 5                   # outside this a piece is reported (times, semitones)


def module(path, name, hint):
    if not path.is_file(): raise RuntimeError(f"{path.name} not found: {hint}")
    spec = importlib.util.spec_from_file_location(name, path); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod


def toon(): return module(SCRIPTS.parents[1] / "welcome" / "scripts" / "_toon.py", "voice_gen_toon", "install the welcome skill next to this one")
def meters(): return module(SCRIPTS.parents[1] / "music-gen" / "scripts" / "render.py", "music_gen_render", "install the music-gen skill next to this one")
def load(path): t = Path(path).read_text(encoding="utf-8"); return toon().loads(t) if Path(path).suffix == ".toon" else json.loads(t)


def ffmpeg():
    if exe := shutil.which("ffmpeg"): return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def ff(*args):
    r = subprocess.run([ffmpeg(), "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode: raise ValueError("ffmpeg: " + r.stderr.strip()[-300:])
    return r.stdout


def read(path):
    """any sound or video file -> samples (n, 2), 48 kHz"""
    import numpy as np
    r = subprocess.run([ffmpeg(), "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not r.stdout: raise ValueError(f"no readable sound in {Path(path).name}: {r.stderr.decode(errors='replace').strip()[-160:]}")
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).astype(float), SR


def write(path, x):
    import soundfile as sf
    sf.write(str(path), x, SR, subtype="PCM_24")


def picture_md5(path): return ff("-i", path, "-map", "0:v:0", "-c", "copy", "-f", "md5", "-").strip()


def seconds(path):
    s = subprocess.run([ffmpeg(), "-nostdin", "-hide_banner", "-i", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", s); return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else None


def mux(video, wav, out):
    if Path(video).resolve() == Path(out).resolve(): raise ValueError("write to a new file: the source video is never overwritten")
    ff("-i", video, "-i", wav, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out)
    return {"mp4": str(out), "picture_same": picture_md5(video) == picture_md5(out)}


# ---------------------------------------------------------------- pitch and length

def pitch(x, sr, lo=75, hi=500, hop=.005):
    """pitch every 5 ms by autocorrelation and the smoothest path; 0 where there is no voice"""
    import numpy as np
    from scipy.signal import butter, fftconvolve, sosfiltfilt
    y = sosfiltfilt(butter(4, [60, 900], "bp", fs=sr, output="sos"), x) if len(x) > 60 else x; q = max(1, sr // 12000); y = y[::q]; r = sr / q
    w = int(.032 * r); n = max(1, int(len(x) / sr / hop)); a0, a1 = int(r / hi), int(r / lo) + 1; full = np.pad(y, (w, w + a1 + w)); win = np.hanning(w)
    at = (np.arange(n) * hop * r).astype(int) + w - w // 2; lag = np.arange(a0, a1); size = 1 << int(np.ceil(np.log2(2 * w + a1))); c = np.zeros((n, len(lag))); e = np.zeros(n)
    for s in range(0, n, 512):                           # in blocks: fast and small in memory
        i = at[s:s + 512, None]; b = full[i + np.arange(w + a1)]; a = b[:, :w] * win; e[s:s + 512] = (a ** 2).sum(1)
        num = np.fft.irfft(np.fft.rfft(b, size) * np.conj(np.fft.rfft(a, size)), size)[:, a0:a1]; den = np.fft.irfft(np.fft.rfft(b ** 2, size) * np.conj(np.fft.rfft(win ** 2, size)), size)[:, a0:a1]
        c[s:s + 512] = num / np.sqrt(np.maximum(e[s:s + 512, None] * den, 1e-18))
    c[e < 1e-9] = 0; g = c - .012 * np.log2(lag / a0); d = g[0]; back = np.zeros(c.shape, int); step = .9 * np.abs(np.log2(lag[:, None] / lag[None]))
    for i in range(1, n): m = d[None] - step; back[i] = m.argmax(1); d = g[i] + m[np.arange(len(lag)), back[i]]
    p = np.zeros(n, int); p[-1] = d.argmax()
    for i in range(n - 1, 0, -1): p[i - 1] = back[i][p[i]]
    v = c[np.arange(n), p]; return np.where((v > .55) & (e > e.max() * 1e-3), r / lag[p], 0.0), hop


def marks(x, sr, f, hop):
    """one mark per voice period; each period is placed where it matches the one before best"""
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    y = sosfiltfilt(butter(2, [60, 2500], "bp", fs=sr, output="sos"), x); n = len(x); at = lambda t: f[min(len(f) - 1, max(0, int(t / sr / hop)))]; out = []; t = 0
    while t < n:
        if at(t) <= 0: out.append((t, 0)); t += int(.005 * sr); continue
        per = sr / at(t); seg = y[t:t + int(per * 1.2)]
        if len(seg) < per * .5: break
        if not (out and out[-1][1]): t += int(np.argmax(seg))
        out.append((t, 1))
        while at(t) > 0:
            per = sr / at(t); h = int(per / 2); r = int(per * .18); c = t + int(per)
            if c + h + r >= n or t - h < 0:
                t = c
                if t < n: out.append((t, 1))
                break
            a, b = y[t - h:t + h], y[c - h - r:c + h + r]; k = np.correlate(b, a, "valid") / np.sqrt((a ** 2).sum() * np.convolve(b ** 2, np.ones(len(a)), "valid") + 1e-12)
            t = c - r + int(k.argmax()); out.append((t, 1))
        t += int(.005 * sr)
    return out


def psola(x, sr, times, hz=None, seed=7):
    """times: [(source second, output second), ...] rising; hz(second, old) -> new pitch"""
    import numpy as np
    f, hop = pitch(x, sr); m = marks(x, sr, f, hop); at = np.array([v[0] for v in m]); voice = [v[1] for v in m]; src = np.array([a for a, _ in times]) * sr; dst = np.array([b for _, b in times]) * sr
    n = int(round(dst[-1])); o, w = np.zeros(n + 6000), np.zeros(n + 6000); rng = np.random.default_rng(seed); t = 0.0
    while t < n:
        s = np.interp(t, dst, src); i = int(np.abs(at - s).argmin())
        if voice[i]: old = f[min(len(f) - 1, int(at[i] / sr / hop))] or 200; new = hz(s / sr, old) if hz else old; half, step, c = int(sr / old), sr / new, at[i]
        else: half = int(.005 * sr); step = half; c = int(s + rng.integers(-60, 61))      # noise: never the same grain twice, or it buzzes
        a, b = c - half, c + half; g = np.pad(x[max(a, 0):min(b, len(x))], (max(0, -a), max(0, b - len(x)))); h = np.hanning(2 * half + 1)[:2 * half]; k = int(round(t)) - half; k0 = max(0, -k); e = min(len(o), k + 2 * half)
        o[k + k0:e] += (g * h)[k0:e - k]; w[k + k0:e] += h[k0:e - k]; t += step
    return (o / np.maximum(w, .35))[:n]


def praat(x, sr, a0, d, length, hz):
    import parselmouth
    from parselmouth.praat import call, run
    run("random_initializeWithSeedUnsafelyButPredictably: 7"); snd = parselmouth.Sound(x, sr); man = call(snd, "To Manipulation", .005, 75, 500)
    if hz:
        tier = call(man, "Extract pitch tier"); n = call(tier, "Get number of points"); pts = [(call(tier, "Get time from index", i + 1), call(tier, "Get value at index", i + 1)) for i in range(n)]
        if n > 1:
            call(tier, "Remove points between", 0, len(x) / sr); [call(tier, "Add point", t, hz(t, h)) for t, h in pts]; call([tier, man], "Replace pitch tier")
    if abs(length - d) >= .002:
        tier = call("Create DurationTier", "d", 0, len(x) / sr); r = length / d
        for t, v in ((0, 1), (a0 - 1e-4, 1), (a0, r), (a0 + d, r), (a0 + d + 1e-4, 1)): call(tier, "Add point", max(t, 0), v)
        call([tier, man], "Replace duration tier")
    return call(man, "Get resynthesis (overlap-add)").values[0]


def engine(want="auto"):
    if want == "own": return "own"
    if importlib.util.find_spec("parselmouth"): return "praat"
    if want == "praat": raise RuntimeError("praat-parselmouth is not installed (pip install praat-parselmouth), or use engine: own")
    return "own"


_memo = {}


def piece(x, p, eng):
    """one source piece with its new length and pitch, plus real sound on both sides for the fades"""
    a, b = p["from"], p["to"]; k0 = max(0, int((a - AROUND) * SR)); s = x[k0:int((b + AROUND) * SR)]; a0 = a - k0 / SR; d = b - a; n = p.get("length") or d; hz = p.get("hz")
    if not hz and abs(n - d) < .002: return s.copy(), a0, a0 + d
    key = (eng, a, b, round(n, 5), hz and tuple(hz), hashlib.md5(s.tobytes()).hexdigest())
    if key not in _memo:
        line = (lambda t, old: hz[0] * (hz[1] / hz[0]) ** min(1, max(0, (t - a0) / d))) if hz else None
        if eng == "praat": q = praat(s, SR, a0, d, n, line)
        else: L = len(s) / SR; q = psola(s, SR, [(0, 0), (a0, a0), (a0 + d, a0 + n), (L, L + n - d)], line)
        _memo[key] = q
    return _memo[key].copy(), a0, a0 + n


# ---------------------------------------------------------------- joins

def rms(s):
    import numpy as np
    return float(np.sqrt(np.mean(s ** 2)) + 1e-9)


def db(v):
    import math
    return 20 * math.log10(v + 1e-9)


def room(x, span, n, seed=1):
    """the quiet sound of the scene, made as long as needed from grains of a pause"""
    import numpy as np
    r = np.random.default_rng(seed); p = x[int(span[0] * SR):int(span[1] * SR)]
    if len(p) < .04 * SR: raise ValueError(f"room span {span} is too short: give at least 0.04 s of a pause")
    g = min(len(p) - 1, int(.18 * SR)); h = g // 2; w = np.sin(np.pi * (np.arange(g) + .5) / g); o = np.zeros(n + 2 * g)
    for i in range(0, n + g, h): k = r.integers(0, len(p) - g + 1); o[i:i + g] += p[k:k + g] * w
    return o[h:h + n]


def blend(ref, new, same):
    """crossfade that keeps the power constant however alike the two sides are"""
    import numpy as np
    t = (np.arange(len(ref)) + .5) / len(ref); a, b = np.cos(np.pi / 2 * t), np.sin(np.pi / 2 * t); return (ref * a + new * b) / np.sqrt(1 + 2 * max(0, same) * a * b)


def alike(a, b):
    import numpy as np
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))


def join(o, s, a0, x):
    """add s to o; the cut moves up to 2.5 ms so that the two waves add up instead of cancelling"""
    import numpy as np
    h = x // 2; r = int(.0025 * SR); ref = o[-x:]; b = s[max(0, a0 - h - r):a0 - h + x + r]
    if len(b) < x: raise ValueError("a piece is shorter than its fade")
    k = np.correlate(b, ref, "valid") / (np.linalg.norm(ref) * np.sqrt(np.convolve(b ** 2, np.ones(x), "valid")) + 1e-9); st = max(0, a0 - h - r) + int(k.argmax()); same = float(k.max())
    return np.concatenate([o[:-x], blend(ref, s[st:st + x], same), s[st + x:]]), st + x, same


def lay(x, ed, eng):
    """all pieces of one edit, joined; also how far the end misses the planned end"""
    import numpy as np
    A, B = ed["start"], ed["end"]; pre, tail = int(.05 * SR), int(.04 * SR); o = x[int(A * SR) - pre:int(A * SR) + tail].copy(); rep = []
    for p in ed["pieces"]:
        f = int((p.get("fade") or 8) * SR / 1000); h = f // 2
        if p["from"] == "gap": n = int(p["length"] * SR); a0 = int(.05 * SR); s = room(x, ed["room"], n + 2 * a0); e0 = a0 + n
        else: s, a0, e0 = piece(x, p, eng); a0, e0 = int(a0 * SR), int(e0 * SR)
        s = s * 10 ** ((p.get("gain") or 0) / 20); o = o[:len(o) - tail + h]; at = A + (len(o) - pre - h) / SR; n0 = len(o); o, st, same = join(o, s, a0, f); tail = len(o) - (n0 + e0 - st)
        if tail < 0: raise ValueError(f"piece {p} is shorter than its fades")
        rep.append({"at": round(at, 3), "from": p["from"], "same": round(same, 2)})
    f = int((ed.get("fade") or 8) * SR / 1000); h = f // 2; end = len(o) - tail + h; miss = int(round((B - A) * SR)) + pre + h - end
    if abs(miss) <= .006 * SR and end + miss <= len(o): end += miss; miss = 0                                     # the last piece runs on (or stops) a moment, in its own sound
    return o[:end], rep, miss, pre, h, f


def fit(x, ed, eng="own"):
    """solves the free lengths and returns (samples from start on, joins, pieces as used)"""
    import numpy as np
    ed = copy.deepcopy(ed); free = [p for p in ed["pieces"] if p.get("free")]
    if not free: raise ValueError(f"edit {ed.get('id')}: mark at least one piece as free")
    for p in free: p["length"] = p.get("length") or p["to"] - p["from"]
    for k in range(16):
        o, rep, miss, pre, h, f = lay(x, ed, eng)
        if abs(miss) <= 2: break
        whole = sum(p["length"] for p in free)
        for p in free: p["length"] = max(.012, p["length"] * (1 + (1 if k < 5 else .6) * miss / SR / whole))        # long sounds take more of the slack
    else:
        if abs(miss) > 48: raise ValueError(f"edit {ed.get('id')}: the pieces miss the end by {miss / 48:.0f} ms; make them shorter or free another one")
    n = int(round((ed["end"] - ed["start"]) * SR)) + pre + h; o = o[:n] if len(o) >= n else np.pad(o, (0, n - len(o))); k = int(ed["end"] * SR); s = x[k - h:k - h + f]
    o[-f:] = blend(o[-f:], s, alike(o[-f:], s)); return o[pre:], rep + [{"at": ed["end"], "from": "original", "same": round(alike(o[-f:], s), 2)}], ed["pieces"], f - h


# ---------------------------------------------------------------- spec

def number(v): return None if v in (None, "", "-") else float(v)


def pair(v):
    if v in (None, "", "-"): return None
    if isinstance(v, (list, tuple)): return tuple(map(float, v))
    q = [float(t) for t in str(v).split("-") if t]; return (q[0], q[-1])


def edits(spec):
    """flat tables of the spec -> edits with their pieces; every problem in one list"""
    out, bad = [], []; rows = spec.get("pieces") or []
    for e in spec.get("edits") or []:
        ed = {"id": str(e["id"]), "start": float(e["start"]), "end": float(e["end"]), "room": pair(e.get("room")), "fade": number(e.get("fade")), "say": e.get("say") or "", "pieces": []}
        for p in rows:
            if str(p["edit"]) != ed["id"]: continue
            gap = str(p["from"]) == "gap"; q = {"from": "gap" if gap else float(p["from"]), "to": None if gap else float(p["to"]), "length": number(p.get("length")), "hz": pair(p.get("hz")), "gain": number(p.get("gain")), "fade": number(p.get("fade")), "free": p.get("free") in (True, "true", "yes", 1)}
            if gap and not q["length"]: bad.append(f"{ed['id']}: a gap needs a length")
            if gap and not ed["room"]: bad.append(f"{ed['id']}: a gap needs the room span of the scene")
            if not gap and not .01 <= q["to"] - q["from"] <= 3: bad.append(f"{ed['id']}: piece {q['from']}-{q['to']} is not between 0.01 and 3 s")
            ed["pieces"].append(q)
        if ed["end"] - ed["start"] < .03: bad.append(f"{ed['id']}: the edit is shorter than 0.03 s")
        if not ed["pieces"]: bad.append(f"{ed['id']}: no pieces")
        out.append(ed)
    out.sort(key=lambda e: e["start"]); bad += [f"{a['id']} and {b['id']} overlap" for a, b in zip(out, out[1:]) if a["end"] > b["start"]]
    if not out: bad.append("no edits")
    if bad: raise ValueError("; ".join(bad))
    return out


def stretch(p, x):
    """what a piece went through: length factor and pitch step"""
    import numpy as np
    if p["from"] == "gap": return None
    r = (p["length"] or p["to"] - p["from"]) / (p["to"] - p["from"]); f, _ = pitch(x[int(p["from"] * SR):int(p["to"] * SR) + 1200], SR); f = f[f > 0]
    return round(r, 2), round(float(12 * np.log2(np.mean(p["hz"]) / np.median(f))), 1) if p["hz"] and len(f) else 0


def repair(x, eds, eng="auto"):
    """x (n, 2) -> repaired copy and report. Outside the edits every sample is the original"""
    import numpy as np
    eng = engine(eng); mid = x.mean(1); side = (x[:, 0] - x[:, 1]) / 2; y = mid.copy(); keep = np.ones(len(mid)); rep = []
    for ed in eds:
        if not .05 <= ed["start"] < ed["end"] <= len(mid) / SR - .05: raise ValueError(f"edit {ed['id']} is outside the recording")
        s, joins, used, over = fit(mid, ed, eng); k = int(ed["start"] * SR); y[k:k + len(s)] = s; q = int(.012 * SR); keep[k + q:k + len(s) - q] = 0; keep[k:k + q] = np.linspace(1, 0, q); keep[k + len(s) - q:k + len(s)] = np.linspace(0, 1, q)
        far = [f"{p['from']}-{p['to']} length x{r[0]} pitch {r[1]:+} st" for p in used if (r := stretch(p, mid)) and (not SAFE_LENGTH[0] <= r[0] <= SAFE_LENGTH[1] or abs(r[1]) > SAFE_PITCH)]
        rep.append({"id": ed["id"], "span": [ed["start"], ed["end"]], "say": ed["say"], "joins": joins, "far_from_source": far})
    out = x.copy(); touched = y != mid; touched |= keep < 1; out[touched] = np.stack([y + side * keep, y - side * keep], 1)[touched]; return out, {"engine": eng, "edits": rep}


def patch(base, new, spans, fade=.02):
    """base with the spans taken from new; 20 ms fades sit on the span edges, everything else is untouched"""
    import numpy as np
    n = min(len(base), len(new)); t = np.arange(n) / SR; w = np.zeros(n)
    for a, b in spans: w = np.maximum(w, np.clip((t - a) / fade + .5, 0, 1) * np.clip((b - t) / fade + .5, 0, 1))
    out = base.copy(); i = np.where(w > 0)[0]; out[i] = base[i] * (1 - w[i, None]) + new[i] * w[i, None]; return out, {"spans": spans, "outside_same": bool((out[:n][w == 0] == base[:n][w == 0]).all())}


def selftest():
    fails, skipped = [], []
    try:
        import numpy as np
        t = np.arange(int(1.2 * SR)) / SR; env = np.clip(np.sin(np.pi * t / 1.2) * 3, 0, 1); v = sum(np.sin(2 * np.pi * 220 * k * t) / k for k in range(1, 9)) * env * .1; f, _ = pitch(v, SR); m = float(np.median(f[f > 0]))
        if abs(m - 220) > 3: fails.append(f"pitch {m:.0f} instead of 220")
        o = psola(v[int(.3 * SR):int(.8 * SR)], SR, [(0, 0), (.5, .7)], lambda s, old: 260); g, _ = pitch(o, SR); g = float(np.median(g[g > 0]))
        if abs(len(o) / SR - .7) > .001 or abs(g - 260) > 5: fails.append(f"psola {len(o) / SR:.3f} s, {g:.0f} Hz")
        x = np.stack([v, v], 1); eds = edits({"edits": [{"id": "a", "start": .5, "end": .7}], "pieces": [{"edit": "a", "from": .3, "to": .4, "free": True}]}); y, r = repair(x, eds, "own")
        if len(y) != len(x) or (y[:int(.495 * SR)] != x[:int(.495 * SR)]).any() or (y[int(.71 * SR):] != x[int(.71 * SR):]).any(): fails.append("samples outside the edit changed")
        try: edits({"edits": [{"id": "a", "start": .5, "end": .7}], "pieces": []}); fails.append("empty edit accepted")
        except ValueError: pass
    except ImportError as e: skipped.append(f"sound checks ({e.name} not installed)")
    return {"status": "ok" if not fails else "fail", "failures": fails, "skipped": skipped}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--json", action="store_true"); sub = ap.add_subparsers(dest="cmd")
    r = sub.add_parser("repair"); r.add_argument("spec", type=Path); r.add_argument("--out", required=True); r.add_argument("--only", help="ids of the edits to render, comma separated")
    p = sub.add_parser("patch"); p.add_argument("base"); p.add_argument("new"); p.add_argument("--span", required=True, help="37.7-40.9[,a-b...]"); p.add_argument("--out", required=True); p.add_argument("--video"); p.add_argument("--mux")
    for q in (r, p): q.add_argument("--json", action="store_true")
    o = ap.parse_args(argv)
    try:
        if o.selftest: res = selftest()
        elif o.cmd == "repair":
            spec = load(o.spec); src = Path(spec["source"]); x, _ = read(src if src.is_absolute() else o.spec.parent / src); eds = edits(spec); only = o.only and o.only.split(",")
            y, rep = repair(x, [e for e in eds if not only or e["id"] in only], spec.get("engine") or "auto"); write(o.out, y); res = {"status": "ok", "wav": o.out, **rep}
        elif o.cmd == "patch":
            if Path(o.base).resolve() == Path(o.out).resolve(): raise ValueError("write to a new file: the approved sound is never overwritten")
            y, rep = patch(read(o.base)[0], read(o.new)[0], [pair(v) for v in o.span.split(",")]); d = seconds(o.video) if o.video else None; y = y[:round(d * SR)] if d else y; write(o.out, y); res = {"status": "ok", "wav": o.out, **rep}
            if o.mux: res |= mux(o.video or o.base, o.out, o.mux)
        else: ap.print_help(); return 2
    except (OSError, ValueError, RuntimeError, ImportError, KeyError) as e: res = {"status": "error", "error": f"{type(e).__name__}: {e}"}
    print(json.dumps(res, ensure_ascii=False)); return 0 if res["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
