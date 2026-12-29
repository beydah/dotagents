#!/usr/bin/env python3
"""Sound effects in code: layered (attack, body, tail), in key when tonal, never twice the same, placed by their anchor.

Every effect knows its anchor - the peak of a whoosh, the end of a riser, the first sample of a hit - so
scripts/audio_mix.py can put exactly that moment on a video frame. Kinds and defaults: references/effects.toon.

Usage:
  sfx.py list [--json]
  sfx.py make whoosh --out whoosh.wav [--len 0.9] [--seed 1] [--variants 3] [--key-root 60 --degree 4] [--json]
  sfx.py --selftest [--json]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SR = 48000
MAJOR = (0, 2, 4, 5, 7, 9, 11)


class _Lazy:
    def __init__(self, name): self._n, self._m = name, None

    def __getattr__(self, a):
        if self._m is None:
            import importlib
            self._m = importlib.import_module(self._n)
        return getattr(self._m, a)


np = _Lazy("numpy")
sig = _Lazy("scipy.signal")


def toon():
    for p in (SKILL.parent / "welcome" / "scripts" / "_toon.py", SKILL.parents[1] / "tools" / "_toon.py"):
        if p.is_file():
            spec = importlib.util.spec_from_file_location("_toon", p)
            mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            return mod
    raise RuntimeError("TOON codec not found: install the welcome skill next to this one")


_KINDS = None


def kinds():
    global _KINDS
    if _KINDS is None:
        _KINDS = {e["kind"]: e for e in toon().load(SKILL / "references" / "effects.toon")["effects"]}
    return _KINDS


# ---------- building blocks ----------
def T(d): return np.arange(int(d * SR)) / SR
def filt(x, f, kind, o=2): return sig.sosfilt(sig.butter(o, f, kind, fs=SR, output="sos"), x)
def ramp(t, a=.002): return np.minimum(1, t / a)
def hz(m): return 440 * 2 ** ((m - 69) / 12)
def tone(f, t): return np.sin(2 * np.pi * np.cumsum(np.broadcast_to(f, t.shape)) / SR)


def air(rng, d, centre, octaves=.8, tilt=0.0):
    """Stereo noise through a band that moves smoothly along centre(u), u = 0..1; no filter zipper noise."""
    n = int(d * SR); x = rng.normal(0, 1, (2, n)); x[1] = .6 * x[0] + .8 * x[1]
    f, tt, Z = sig.stft(x, SR, nperseg=1024, noverlap=768); c = centre(np.clip(tt / d, 0, 1))
    g = np.exp(-(np.log2((f[:, None] + 1) / c[None, :]) ** 2) / (2 * octaves ** 2)) * (np.maximum(f, 30)[:, None] / 1000) ** tilt
    y = sig.istft(Z * g, SR, nperseg=1024, noverlap=768)[1][:, :n]
    y = np.pad(y, ((0, 0), (0, max(0, n - y.shape[1])))); loud = np.sqrt((y ** 2).mean()) + 1e-9
    return y / loud * .2


def sweep_pan(x, a, b):
    p = np.linspace(a, b, x.shape[1]); return np.vstack([x[0] * np.cos((p + 1) * np.pi / 4), x[1] * np.sin((p + 1) * np.pi / 4)]) * 1.414


def room(x, sec, wet, seed=3):
    """Short natural tail: early reflections and a darkening noise tail."""
    x = np.atleast_2d(x); x = np.vstack([x, x]) if len(x) == 1 else x
    n = int(sec * 1.2 * SR); t = np.arange(n) / SR; rng = np.random.default_rng(seed); ir = np.zeros((2, n))
    for c in range(2):
        z = rng.normal(0, 1, n); ir[c] = (filt(z, 1800, "low", 1) * 10 ** (-3 * t / sec) + .5 * filt(z, 2500, "high", 1) * 10 ** (-3 * t / (sec * .45))) * np.minimum(1, t / .008)
        for ms, g in ((7, 9), (13, 6), (22, 4)):
            ir[c, int((ms + 1.6 * c) / 1000 * SR)] += g * (1 if ms % 2 else -1)
    ir /= np.sqrt((ir ** 2).sum(1, keepdims=True)); m = x.shape[1] + n
    out = np.zeros((2, m)); out[:, :x.shape[1]] = x
    return out + wet * np.vstack([sig.fftconvolve(filt(x[c], 160, "high"), ir[c])[:m - 1].tolist() + [0] for c in range(2)])


def modes(rng, freqs, decays, amps, d, spread=.012):
    """Struck body: a few ringing modes, each strike slightly different."""
    t = T(d); return sum(a * np.sin(2 * np.pi * f * (1 + rng.normal(0, spread)) * t + rng.uniform(0, 1)) * np.exp(-t / dc) for f, dc, a in zip(freqs, decays, amps)) * ramp(t, .0006)


def tick_noise(rng, lo, hi, dec, d=.05):
    t = T(d); return filt(rng.normal(0, 1, len(t)), (lo, hi), "band") * np.exp(-t / dec) * ramp(t, .0004)


def put(parts, d):
    """Sum mono or stereo layers given as (time, gain, signal)."""
    out = np.zeros((2, int(d * SR) + 1))
    for at, g, x in parts:
        x = np.atleast_2d(x); i = int(at * SR); n = min(x.shape[1], out.shape[1] - i)
        if n > 0:
            out[:, i:i + n] += g * x[:, :n]
    return out


# ---------- the effects: each returns (stereo signal, anchor in seconds) ----------
def build(kind, rng, d, note):
    v = lambda s=.06: float(np.exp(rng.normal(0, s)))                      # small honest differences between takes
    if kind in ("whoosh", "swipe", "air", "page", "slide"):
        lo, top, end, octv, pk = {"whoosh": (350, 1400, 350, .75, .48), "swipe": (900, 4200, 1500, .6, .42), "air": (280, 900, 300, .9, .5),
                                  "page": (1400, 5200, 2200, .8, .45), "slide": (500, 1500, 700, .8, .4)}[kind]
        pk = min(.7, max(.3, pk * v(.08))); top *= v(.1); c = lambda u: np.where(u < pk, lo * (top / lo) ** (u / pk), top * (end / top) ** ((u - pk) / (1 - pk)))
        x = air(rng, d, c, octv); u = np.linspace(0, 1, x.shape[1]); e = np.where(u < pk, (u / pk) ** 2.2, np.maximum(0, 1 - (u - pk) / (1 - pk)) ** 2.6)
        if kind in ("page", "slide"):                                      # paper: crackling grain on top of the air
            g = np.abs(filt(rng.normal(0, 1, x.shape[1]), 45 if kind == "slide" else 90, "low")); x = x * (.35 + g / g.max() * 1.3)
        else:
            x = x + .5 * air(rng, d, lambda u: c(u) * .33, .6)             # body under the hiss
        side = rng.choice((-1, 1)) * (.55 if kind != "air" else .25); x = sweep_pan(x * e, -side, side)
        return room(x, .5, .16), pk * d
    if kind == "riser":
        x = air(rng, d, lambda u: 300 * 30 ** u, .7); u = np.linspace(0, 1, x.shape[1]); f = hz(note - 24) * 4 ** (u ** 1.4)
        x = x * u ** 2.4 + .05 * (tone(f, u) + .5 * tone(f * 1.006, u)) * u ** 2; x[:, -96:] *= np.linspace(1, 0, 96)
        return x, d
    if kind == "reverse":
        x = room(put([(0, 1, modes(rng, [hz(note + k) for k in (12, 19, 24, 31)], [.5] * 4, [.2, .15, .12, .06], d)), (0, .5, tick_noise(rng, 3000, 9000, .25, d))], d), 1.0, .5)
        x = x[:, :int(d * SR)][:, ::-1] * np.linspace(0, 1, int(d * SR)) ** 1.3; x[:, -96:] *= np.linspace(1, 0, 96)
        return x, d
    if kind in ("impact", "boom", "thud", "stamp"):
        size = {"impact": 1, "boom": .9, "thud": .35, "stamp": .3}[kind]; t = T(max(.3, d * .6)); f0 = {"impact": 41, "boom": 38, "thud": 74, "stamp": 92}[kind] * v(.05)
        body = tone(f0 * (1 + 2.6 * np.exp(-t / .028)), t) * np.exp(-t / (.5 * size)) * ramp(t, .001)
        low = filt(rng.normal(0, 1, len(t)), (25, 260), "band") * np.exp(-t / (.22 * size)); layers = [(0, .75, np.tanh(1.6 * body)), (0, .35, low)]
        if kind != "boom":
            layers.append((0, {"impact": .5, "thud": .18, "stamp": .5}[kind], tick_noise(rng, 300, 3500, {"impact": .035, "thud": .02, "stamp": .016}[kind], .25)))
        if kind in ("impact", "stamp"):
            layers.append((0, .22, tick_noise(rng, 2000, 12000, .003 if kind == "impact" else .005)))
        x = put(layers, len(t) / SR); return room(x, {"impact": 1.8, "boom": 1.5}.get(kind, .35), .3 if size > .5 else .14), 0.0
    if kind == "pop":
        t = T(.16); f = 260 * v(.12) * (1 + 1.5 * np.exp(-t / .018)); return room(put([(0, .6, tone(f, t) * np.exp(-t / .035) * ramp(t, .002)), (0, .08, tick_noise(rng, 1500, 5000, .004))], .16), .25, .12), 0.0
    if kind in ("tick", "click", "key", "tock"):
        a = v(.07)
        x = {"tick": lambda: put([(0, .5, tick_noise(rng, 2500, 9000, .004)), (0, .15, modes(rng, (2900 * a, 4700 * a), (.008, .005), (1, .5), .06))], .08),
             "click": lambda: put([(0, .5, tick_noise(rng, 1200, 6000, .005)), (0, .3, modes(rng, (620 * a, 1900 * a), (.012, .008), (1, .6), .08)), (.052 * a, .22, tick_noise(rng, 1800, 7000, .004))], .12),
             "key": lambda: put([(0, .45, tick_noise(rng, 1500, 7000, .006)), (0, .35, modes(rng, (240 * a, 830 * a, 2100 * a), (.018, .012, .006), (1, .6, .4), .09)), (.07 * a, .16, tick_noise(rng, 2500, 8000, .004))], .14),
             "tock": lambda: put([(0, .8, modes(rng, (780 * a, 1240 * a, 2350 * a), (.035, .02, .01), (1, .45, .25), .14)), (0, .12, tick_noise(rng, 1500, 5000, .004))], .16)}[kind]()
        return room(x, .22, .10), 0.0
    if kind == "typing":
        out, t = [], 0.0
        while t < d:
            out.append((t, float(rng.uniform(.6, 1)), build("key", rng, .09, note)[0])); t += float(rng.choice((.085, .105, .13, .24), p=(.4, .3, .2, .1)) * v(.15))
        return put(out, d + .3), 0.0
    if kind == "pencil":
        x = air(rng, d, lambda u: 3200 + 900 * np.sin(u * 9), .7); g = np.abs(filt(rng.normal(0, 1, x.shape[1]), 28, "low")); u = np.linspace(0, 1, x.shape[1])
        return room(x * (.25 + g / g.max()) * np.minimum(1, np.minimum(u / .04, (1 - u) / .12)), .25, .1), 0.0
    if kind == "shutter":
        return room(put([(0, .5, tick_noise(rng, 900, 6000, .008)), (.012, .3, modes(rng, (410, 1500), (.02, .01), (1, .5), .08)), (.085 * v(), .5, tick_noise(rng, 1100, 7000, .010)), (.09, .2, tick_noise(rng, 300, 900, .02))], .2), .25, .12), 0.0
    if kind == "room":
        return air(rng, d, lambda u: 220 + 0 * u, 1.6) * .5, 0.0
    bell = lambda m, dec, g=1.0: g * modes(rng, [hz(m) * r for r in (1, 2.0, 3.01, 4.1, 5.4)], [dec, dec * .55, dec * .3, dec * .16, dec * .09], [.5, .2, .1, .06, .03], dec * 4, .0008)
    seq = {"bell": [(0, note, .55, 1)], "coin": [(0, note + 24, .10, .7), (.075, note + 29, .28, 1)], "notify": [(0, note + 12, .18, .9), (.12, note + 19, .30, 1)],
           "success": [(0, note, .22, .8), (.10, note + 7, .24, .9), (.20, note + 12, .45, 1)], "chime": [(0, note, .55, .8), (.16, note + 4, .6, .85), (.32, note + 7, .8, 1)],
           "sparkle": [(float(k * .055 + rng.uniform(0, .02)), note + 24 + int(rng.choice((0, 2, 4, 7, 9, 12))), .25, float(.35 + .5 * np.sin(np.pi * (k + 1) / 15))) for k in range(14)]}[kind]
    mallet = [(at, .10 * g, tick_noise(rng, 1200, 4500, .005)) for at, _, _, g in seq] if kind != "sparkle" else []
    x = put([(at, g, bell(m, dec)) for at, m, dec, g in seq] + mallet, d + .4); x = filt(x, 9000, "low", 1)
    return room(x, 1.1, .22), 0.0


def make(kind, seed=0, length=None, key_root=60, degree=0, octave=0):
    """(stereo array, anchor seconds). Loudest 60 ms at -20 dBFS RMS, so `db` in the table means the same for every kind."""
    k = kinds()
    if kind not in k:
        raise ValueError(f"unknown effect {kind}; known: {', '.join(k)}")
    rng = np.random.default_rng([seed, sum(map(ord, kind))]); note = key_root + MAJOR[degree % 7] + 12 * (octave + degree // 7)
    x, anchor = build(kind, rng, float(length or k[kind]["len"]), note)
    x = filt(x, 28, "high"); w = int(.06 * SR); e = sig.fftconvolve((x ** 2).mean(0), np.ones(w) / w, "same")
    x = x / np.sqrt(max(e.max(), 1e-12)) * .1; n = min(x.shape[1], 480); x[:, -n:] *= np.linspace(1, 0, n)
    pk = np.abs(x).max()
    return (x * .9 / pk if pk > .9 else x), anchor


def write(path, x):
    import wave
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(x.T, -1, 1) * 32767).astype("<i2").tobytes())


def selftest():
    fails = []; k = kinds()
    if any(e["anchor"] not in ("onset", "peak", "end") for e in k.values()):
        fails.append("anchor names")
    try:
        import numpy, scipy.signal  # noqa: F401,E401
    except ImportError as e:
        return {"status": "ok" if not fails else "fail", "selftest": "sfx.py", "failures": fails, "skipped": [f"sound checks ({e.name} not installed)"]}
    for name, e in k.items():
        x, a = make(name, 1, 1.5 if name == "room" else None)
        if x.shape[0] != 2 or not np.isfinite(x).all() or np.abs(x).max() < .02 or np.abs(x).max() > 1:
            fails.append(f"{name}: bad signal")
        env = sig.fftconvolve((x ** 2).mean(0), np.ones(960) / 960, "same"); top = int(env.argmax()) / SR
        if e["anchor"] != "onset" and abs(top - a) > .16 * float(e["len"]):
            fails.append(f"{name}: loudest at {top:.2f} s, anchor {a:.2f} s")
        if e["anchor"] == "onset" and name not in ("room", "typing", "pencil", "sparkle", "chime", "success", "notify", "coin") and env[:1500].max() < .4 * env.max():
            fails.append(f"{name}: weak start, loudest at {top:.2f} s")
    a, b = make("whoosh", 1)[0], make("whoosh", 2)[0]
    if a.shape == b.shape and np.allclose(a, b):
        fails.append("takes are identical")
    return {"status": "ok" if not fails else "fail", "selftest": "sfx.py", "failures": fails, "skipped": []}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", nargs="?", choices=("list", "make")); ap.add_argument("kind", nargs="?"); ap.add_argument("--out")
    ap.add_argument("--len", type=float); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--variants", type=int, default=1)
    ap.add_argument("--key-root", type=int, default=60); ap.add_argument("--degree", type=int, default=0)
    ap.add_argument("--json", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.selftest:
            res = selftest()
        elif a.command == "list":
            res = {"status": "ok", "effects": list(kinds().values())}
        elif a.command == "make" and a.kind and a.out:
            files = []
            for i in range(a.variants):
                x, anchor = make(a.kind, a.seed + i, a.len, a.key_root, a.degree); p = Path(a.out); p = p if a.variants == 1 else p.with_stem(f"{p.stem}-{i + 1}")
                write(p, x); files.append({"wav": str(p), "seconds": round(x.shape[1] / SR, 3), "anchor_s": round(anchor, 3)})
            res = {"status": "ok", "files": files}
        else:
            ap.error("use: list, or make <kind> --out file.wav")
    except (ValueError, OSError, RuntimeError, ImportError) as e:
        res = {"status": "error", "error": str(e)}
    print(json.dumps(res, ensure_ascii=False) if a.json else json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
