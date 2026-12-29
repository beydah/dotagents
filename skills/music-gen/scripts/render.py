#!/usr/bin/env python3
"""Play and mix a score: human timing and touch, sampled instruments, one room, balanced buses, safe master.

The score (compose.py) says what to play; this file decides how. Sampled instruments come from the pack
(samples.py); electronic sounds are synthesised here. Same score + seed = same audio.

Usage:
  render.py score.json --out music.wav [--lufs -16] [--stems DIR] [--dry] [--json]
  render.py --selftest [--json]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SR = 48000


class _Lazy:
    """numpy / scipy load on first use, so --help and the pure checks run without them."""
    def __init__(self, name): self._n, self._m = name, None

    def __getattr__(self, a):
        if self._m is None:
            import importlib
            self._m = importlib.import_module(self._n)
        return getattr(self._m, a)


np = _Lazy("numpy")
sig = _Lazy("scipy.signal")


def sibling(name):
    spec = importlib.util.spec_from_file_location(f"music_gen_{name}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


# ---------- performance ----------
ROLE_VEL = {"lead": .08, "double": .02, "comp": -.05, "pad": -.03, "bass": .02, "drums": 0, "color": -.04, "echo": -.05, "swell": 0}
ROLE_MS = {"lead": -8, "double": -4, "bass": 2, "comp": 0, "color": 3}
LATE = ("claps", "snare", "synth-clap")            # backbeat a touch behind
SLOW = {"violins": 85, "violas": 90, "cellos": 80, "bass": 70, "horn": 55, "flute": 45, "clarinet": 45}  # ms before the beat, so the tone speaks on it
RUBATO = {"film": .05, "warm": .028, "ambient": .02, "cinematic": .008}


def perform(score, seed=0):
    """Events in seconds: {t, d, inst, art, midi, vel, pan, part, role}. The hit stays exactly on time."""
    rng = np.random.default_rng([score["seed"], score["option"], score.get("take", 0), seed])
    spb, nb, st = 60 / score["bpm"], score["beats"], score["style"]
    rub, sw = RUBATO.get(st, 0), float(score.get("swing") or 0)
    n = int((nb + 16) * 2) + 4
    drift = np.zeros(n)                              # shared groove: neighbouring eighths lean the same way
    for i in range(1, n):
        drift[i] = .72 * drift[i - 1] + rng.normal(0, .0028)

    def clock(b):
        t = b
        if b < nb:
            t += rub * np.sin(np.pi * (b % 4) / 4) * (1 if int(b // 4) % 2 else -1)
            if rub and b > nb - 3:
                t -= 1.6 * rub * np.sin(np.pi * (b - (nb - 3)) / 3)
        f = b % 1
        if sw and min(abs(f - .5), abs(f - .25), abs(f - .75)) < .01:
            t += sw * (.5 if abs(f - .5) < .01 else .25)
        return score["start"] + t * spb

    out = []
    for name, p in score["parts"].items():
        role, inst, art = p["role"], p["inst"], p["art"]
        groups = {}
        for k in p["notes"]:
            groups.setdefault(k[0], []).append(k)
        walk = 0.0
        for b in sorted(groups):
            g = sorted(groups[b], key=lambda k: k[2]); on_hit = abs(b - nb) < 1e-6
            shared = 0 if on_hit or b == 0 else drift[min(n - 1, int(b * 2))]
            t0 = clock(b) + shared + (0 if on_hit else rng.normal(0, .0022)) + (0 if on_hit else ROLE_MS.get(role, 0) / 1000)
            if inst in LATE and not on_hit:
                t0 += .006
            roll = .014 if len(g) >= 3 and inst in ("piano", "epiano", "harp", "vibes") else 0
            walk = .6 * walk + rng.normal(0, .022)
            for i, (beat, dur, midi, vel, pan) in enumerate(g):
                v = vel + ROLE_VEL.get(role, 0) + walk + rng.normal(0, .012) + (.03 if b % 4 == 0 else -.015 if b % 1 else 0)
                if len(g) >= 3:
                    v += .05 if i == len(g) - 1 else -.02
                end = clock(min(b + dur, nb)) if b < nb < b + dur + .01 and role != "swell" else clock(b) + dur * spb
                t = t0 + i * roll
                if inst in SLOW and art == "sus":
                    t -= SLOW[inst] / 1000 * (.4 if on_hit else 1)      # on the hit the hammer notes must be heard first
                out.append({"t": max(0.0, t), "d": max(.05, end - t), "inst": inst, "art": art, "midi": midi, "vel": float(min(1, max(.06, v))),
                            "pan": pan, "part": name, "role": role, "at": clock(b)})
    return sorted(out, key=lambda e: e["t"])


# ---------- sampled instruments ----------
class Bank:
    RELEASE = {"piano": .32, "epiano": .22, "harp": .9, "vibes": .8, "glock": 1.4, "marimba": .5, "strum": .35}

    def __init__(self, seed=0):
        S = sibling("samples"); man = S.manifest(); self.root = S.pack_dir(man)
        f = self.root / "index.json"
        if not f.is_file():
            raise FileNotFoundError("instrument pack missing: run samples.py build --write (ask the user first)")
        self.pitched, self.hits, self.cache, self.used = {}, {}, {}, set()
        for k, e in json.loads(f.read_text(encoding="utf-8")).items():
            key = (e["id"], e["art"])
            if "midi" in e:
                self.pitched.setdefault(key, {}).setdefault(e["midi"], []).append((e["layer"], k, e))
            else:
                self.hits.setdefault(key, []).append((e["layer"], e.get("piece", ""), k, e))
        self.rng = np.random.default_rng(seed); self.last = {}

    def audio(self, k, e, ratio=1.0):
        c = (k, round(ratio, 5))
        if c not in self.cache:
            import soundfile as sf
            x = sf.read(self.root / "audio" / k, dtype="float32", always_2d=True)[0].T * e["gain"]
            if abs(ratio - 1) > 1e-4:
                import soxr
                x = soxr.resample(x.T, SR * ratio, SR).T.astype("float32")
            self.cache[c] = x
        self.used.add(e["repo"])
        return self.cache[c]

    def play(self, inst, art, midi, vel, dur):
        if (inst, art) in self.hits:
            rows = self.hits[inst, art]; layers = sorted({r[0] for r in rows})
            want = layers[min(len(layers) - 1, int(vel * len(layers)))]
            if inst == "timpani":                       # five drums, tuned: pick the piece by pitch class
                pcs = sorted({r[1] for r in rows}); rows = [r for r in rows if r[1] == pcs[(midi % 12) * len(pcs) // 12]]
            rows = [r for r in rows if r[0] == want] or rows
            pick = [r for r in rows if r[2] != self.last.get((inst, art))] or rows
            r = pick[int(self.rng.integers(len(pick)))]; self.last[inst, art] = r[2]
            return self.audio(r[2], r[3], 2 ** (self.rng.normal(0, .12) / 12)) * vel ** 1.5
        notes = self.pitched[inst, art]
        base = min(notes, key=lambda m: (abs(midi - m) + (.4 if m < midi else 0), m))
        rows = sorted(notes[base], key=lambda r: r[0]); pos = vel * len(rows) - .5
        a = rows[int(min(len(rows) - 1, max(0, np.floor(pos))))]; b = rows[int(min(len(rows) - 1, max(0, np.floor(pos) + 1)))]
        w = float(min(1, max(0, (pos - np.floor(pos) - .35) / .3))) if a is not b else 0
        r = lambda q: 2 ** ((midi - base - q[2]["cents"] / 100) / 12)
        x = self.audio(a[1], a[2], r(a)) if w < 1 else self.audio(b[1], b[2], r(b))
        n = int((dur + (self.RELEASE.get(inst, .3))) * SR) + 1
        slow = inst in SLOW and art == "sus"
        x = self.loop(x, n) if slow else x[:, :n]
        if 0 < w < 1 and not slow:
            y = self.audio(b[1], b[2], r(b))[:, :x.shape[1]]; x = x[:, :y.shape[1]] * np.sqrt(1 - w) + y * np.sqrt(w)
        x = x.copy(); n = x.shape[1]; t = np.arange(n) / SR
        if slow:
            att = .07 + .11 * (1 - vel) + (.05 if dur > 2 else 0); rel = min(.5, .16 + dur * .1)
            u = np.clip(t / max(dur, .1), 0, 1)
            env = np.sin(np.clip(t / att, 0, 1) * np.pi / 2) ** 1.4 * (.80 + .20 * np.sin(np.pi * np.clip(u * .9 + .05, 0, 1)))
            env *= np.cos(np.clip((t - dur) / rel, 0, 1) * np.pi / 2) ** 2
        else:
            rel = self.RELEASE.get(inst, .12)
            env = np.where(t < dur, 1.0, np.exp(-(np.maximum(t, dur) - dur) / (rel / 4)))
            env[-min(n, 480):] *= np.linspace(1, 0, min(n, 480))
        x *= env
        if len(rows) < 3:                               # one or two layers: soft notes are also darker
            fc = 1500 + 11000 * vel ** 1.4
            x = .25 * x + .75 * lp(x, fc)
        return x * vel ** 1.55

    @staticmethod
    def loop(x, n):
        """Sustain past the end of the recording with long equal-power crossfades."""
        if x.shape[1] >= n:
            return x[:, :n]
        L = x.shape[1]; a = int(.28 * L); f = int(.22 * L); body = x[:, a:int(.9 * L)]; out = x[:, :int(.9 * L)]
        w = np.linspace(0, np.pi / 2, f)
        while out.shape[1] < n:
            out = np.hstack([out[:, :-f], out[:, -f:] * np.cos(w) + body[:, :f] * np.sin(w), body[:, f:]])
        return out[:, :n]


# ---------- synthesised sounds ----------
def lp(x, f, o=1): return sig.sosfilt(sig.butter(o, min(f, SR * .45), "low", fs=SR, output="sos"), x)
def hp(x, f, o=1): return sig.sosfilt(sig.butter(o, f, "high", fs=SR, output="sos"), x)
def bp(x, a, b, o=2): return sig.sosfilt(sig.butter(o, (a, b), "band", fs=SR, output="sos"), x)


def hz(m): return 440 * 2 ** ((m - 69) / 12)


def blsaw(f, t, ph=0.0):
    """Band-limited saw from harmonics (no aliasing)."""
    k = np.arange(1, max(2, int(min(60, 14000 // f))))
    return sum(np.sin(2 * np.pi * h * f * t + h * ph) / h for h in k) * .6


def synth(inst, art, midi, vel, dur, rng):
    f = hz(midi)
    if inst == "synth-kick":
        t = np.arange(int(.42 * SR)) / SR; hard = art == "hard"
        ph = 2 * np.pi * np.cumsum(46 + (150 if hard else 95) * np.exp(-t / .028)) / SR
        x = np.tanh((1.8 if hard else 1.25) * np.sin(ph)) * np.exp(-t / (.15 if hard else .12)) + .16 * hard * hp(rng.normal(0, 1, len(t)), 2500) * np.exp(-t / .003)
        return np.vstack([x, x]) * vel ** 1.3 * .5
    if inst == "synth-clap":
        t = np.arange(int(.32 * SR)) / SR; e = sum(np.where(t >= d, np.exp(-(t - d) / .006), 0) for d in (0, .011, .021)) + np.where(t >= .03, np.exp(-(t - .03) / .075), 0)
        x = np.vstack([bp(rng.normal(0, 1, len(t)), 900, 5200) * e for _ in range(2)])
        return (x * .6 + x.mean(0) * .4) * vel ** 1.3 * .22
    if inst == "synth-hat":
        t = np.arange(int(.12 * SR)) / SR
        x = hp(rng.normal(0, 1, len(t)), 7200, 2) * np.exp(-t / (.018 + .02 * vel)); return np.vstack([x, x]) * vel ** 1.4 * .14
    n = int((dur + .5) * SR); t = np.arange(n) / SR
    if inst == "synth-bass":
        gate = np.minimum(1, t / .006) * np.where(t < dur, 1, np.exp(-(t - dur) / .035))
        if art == "sub":
            x = np.tanh(2.2 * np.sin(2 * np.pi * (f * t + .8 * (1 - np.exp(-t * 30))))) * np.exp(-t / 1.1)
        elif art == "round":
            x = np.sin(2 * np.pi * f * t) + .42 * np.sin(4 * np.pi * f * t) * np.exp(-t / .5) + .16 * np.sin(6 * np.pi * f * t) * np.exp(-t / .22); x = np.tanh(1.3 * x) * np.exp(-t / 1.6)
        else:
            s = blsaw(f, t); x = .75 * np.sin(2 * np.pi * f * t) + .8 * (lp(s, 420, 2) + lp(s, 1900, 2) * np.exp(-t / .07)); x = np.tanh(1.2 * x)
        return np.vstack([x, x]) * gate * vel ** 1.2 * .3
    if inst == "synth-pluck":
        out = []
        for d in (-6, 6):
            s = blsaw(f * 2 ** (d / 1200), t, rng.uniform(0, 6)); out.append(lp(s, 5200, 2) * np.exp(-t / .05) * .5 + lp(s, 1500, 2) * np.exp(-t / .22) + .35 * np.sin(2 * np.pi * f * t) * np.exp(-t / .35))
        return np.vstack(out) * np.minimum(1, t / .003) * vel ** 1.4 * .3
    n = int((dur + .9) * SR); t = np.arange(n) / SR                            # synth-pad
    out = np.zeros((2, n))
    for d, l in ((-9, .8), (-3, .35), (4, .65), (10, .2)):
        s = blsaw(f * 2 ** (d / 1200), t, rng.uniform(0, 6)); out += np.vstack([s * l, s * (1 - l)])
    lfo = 1500 + 900 * vel
    return lp(out, lfo, 2) * np.minimum(1, t / .35) * np.where(t < dur, 1, np.exp(-(t - dur) / .22)) * vel ** 1.2 * .16


# ---------- space, loudness, master ----------
def make_ir(rt, seed, pre=.012, bright=.45, size=1.0):
    """Room impulse response: early reflections, then noise whose highs die faster than its lows."""
    rng = np.random.default_rng(seed); n = int((rt * 1.25 + pre) * SR); t = np.arange(n) / SR; ir = np.zeros((2, n))
    for ch in range(2):
        z = rng.normal(0, 1, n)
        for (a, b), k in (((90, 400), 1.05), ((400, 2200), 1.0), ((2200, 9000), bright)):
            ir[ch] += bp(z, a, b, 1) * 10 ** (-3 * t / (rt * k))
        d = int(pre * SR); ir[ch] = np.concatenate([np.zeros(d), ir[ch][:n - d] * np.minimum(1, t[:n - d] / (.03 * size))])
    ir *= .5 / np.sqrt((ir ** 2).sum(1).mean())
    for ms, g in ((7, .22), (13, .17), (21, .14), (34, .10), (47, .07)):
        for ch in range(2):
            ir[ch, int((ms * size + ch * 1.7) / 1000 * SR)] += g * (1 if (ms + ch) % 2 else -1)
    return ir


def kweight(x):
    x = sig.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x)
    return sig.lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], x)


def lufs(x):
    """Integrated loudness, BS.1770-4 (48 kHz, two channels)."""
    y = kweight(x); b, h = int(.4 * SR), int(.1 * SR)
    if y.shape[1] < b:
        return -70.0
    e = np.concatenate([[0], np.cumsum((y ** 2).sum(0))]); i = np.arange(0, y.shape[1] - b + 1, h)
    z = (e[i + b] - e[i]) / b; l = -.691 + 10 * np.log10(z + 1e-12); z = z[l > -70]
    if not len(z):
        return -70.0
    l = -.691 + 10 * np.log10(z); g = -.691 + 10 * np.log10(z.mean()) - 10
    return float(-.691 + 10 * np.log10(z[l > g].mean()))


def true_peak(x):
    return float(20 * np.log10(np.abs(sig.resample_poly(x, 4, 1, axis=1)).max() + 1e-12))


#         role   level against the lead (LU), hall send, room send, high-pass
ROLE_MIX = {"lead": (0, .26, .10, 130), "double": (-6, .30, .08, 180), "comp": (-6, .18, .12, 90), "pad": (-8.5, .34, .06, 140), "bass": (-7, .02, .05, 34),
            "drums": (-6, .05, .14, 32), "color": (-13, .40, .05, 300), "echo": (-9, .42, .05, 200), "swell": (-13, .22, .05, 250)}
TRIM = {"shimmer": -7, "triangle": -5, "chimes": -4, "crash": -3, "bass-pad": -1, "horn-pad": -2, "strum": -2}   # parts that stick out at equal loudness
DRUM_LEVEL = {"house": -1.5, "funk": -2.5, "trap": -2.5, "electronic": -3, "lofi": -4, "cinematic": -4, "advert": -5.5, "playful": -6.5, "jazz": -8, "ambient": -13}
HALL = {"cinematic": 2.6, "film": 2.4, "warm": 2.0, "ambient": 2.6, "advert": 1.5, "playful": 1.0, "jazz": .9, "lofi": 1.1}
#         band shares wanted in dB of the total: <120, 120-500, 500-2k, 2k-8k Hz;
#         calibrated 2026-12 on 13 licensed library tracks: acoustic ones carry most energy in 120-500 Hz, beat tracks below 120 Hz
TILT = {"default": (-9.0, -2.6, -6.5, -17.0), "cinematic": (-5.5, -3.0, -7.0, -17.0), "film": (-9.0, -2.0, -8.0, -20.0), "ambient": (-10.0, -1.8, -8.0, -22.0),
        "advert": (-5.5, -3.6, -6.5, -15.0), "playful": (-10.0, -3.2, -4.4, -14.5), "jazz": (-6.5, -2.8, -7.0, -17.0), "lofi": (-4.5, -3.0, -7.5, -19.0),
        "electronic": (-3.5, -4.8, -9.0, -14.5), "funk": (-4.0, -4.4, -8.5, -14.0), "house": (-2.8, -5.5, -10.0, -14.0), "trap": (-2.4, -5.8, -11.0, -14.5)}
BANDS = ((20, 120), (120, 500), (500, 2000), (2000, 8000))


def band_shares(x):
    f, p = sig.welch(x.mean(0), SR, nperseg=8192); tot = p[(f >= 20) & (f < 16000)].sum() + 1e-20
    return [float(10 * np.log10(p[(f >= a) & (f < b)].sum() / tot + 1e-9)) for a, b in BANDS]


def shelf(x, f, db, kind):
    """First-order shelf by adding or removing a filtered copy."""
    y = lp(x, f) if kind == "low" else hp(x, f)
    return x + y * (10 ** (db / 20) - 1)


def ride(score):
    """Fader points (s, dB) from the section energies, half a beat of travel."""
    spb = 60 / score["bpm"]; pts = []
    for s in score["sections"]:
        db = (s["energy"] - .8) * 5.5; pts += [(score["start"] + (s["from"] + .01) * spb, db), (score["start"] + (s["to"] - .5) * spb, db)]
    if len(score["sections"]) <= 2:
        pts = [(0, 0.0), (score["hit"], 0.0)]
    last = pts[-1][1]                                  # after the hit everything lets go, sustained strings too
    return pts + [(score["hit"] + .3, last), (score["seconds"], last - 9)]


def mix(events, seconds, style, seed=0, target=-16.0, bank=None, curve=None):
    bank = bank or Bank(seed); rng = np.random.default_rng(seed + 5); N = int(seconds * SR) + int(3 * SR); stems, roles = {}, {}
    for e in events:
        x = synth(e["inst"], e["art"], e["midi"], e["vel"], e["d"], rng) if e["inst"].startswith("synth-") else bank.play(e["inst"], e["art"], e["midi"], e["vel"], e["d"])
        t = e["t"]
        if e["role"] == "swell":                        # the loudest moment of the swell lands on the event
            env = sig.fftconvolve(np.abs(x).mean(0), np.ones(2400) / 2400, "same"); t = e["at"] - int(np.argmax(env)) / SR
        i = int(round(t * SR)); x = x[:, max(0, -i):]; i = max(0, i); x = x[:, :max(0, N - i)]
        g = e["pan"]; L, R = np.cos((g + 1) * np.pi / 4) * 1.414, np.sin((g + 1) * np.pi / 4) * 1.414
        b = stems.setdefault(e["part"], np.zeros((2, N))); roles[e["part"]] = e["role"]
        b[0, i:i + x.shape[1]] += x[0] * L; b[1, i:i + x.shape[1]] += x[1] * R
    by_role = {}
    for p, r in roles.items():
        by_role.setdefault(r, []).append(p)
    hall = np.zeros((2, N)); room = np.zeros((2, N)); dry = np.zeros((2, N)); done = {}
    for r, parts in by_role.items():
        lvl, sh, sr_, cut = ROLE_MIX[r]; lvl = DRUM_LEVEL.get(style, lvl) if r == "drums" else lvl
        for p in parts:
            stems[p] = hp(stems[p], cut, 2)
            if r in ("comp", "lead") and any(k in p for k in ("piano", "lead", "keys")):
                stems[p] = stems[p] - .28 * bp(stems[p], 170, 330, 1)          # boxiness out
        if r != "drums":                               # parts of one role sit level with each other; a kit keeps its own balance
            for p in parts:
                l = lufs(stems[p]); stems[p] *= 10 ** ((-26 + TRIM.get(p, 0) - l) / 20) if l > -69 else 0
        grp = sum(stems[p] for p in parts)
        if r == "bass":                                # harmonics that a phone speaker can play
            for p in parts:
                h = bp(np.tanh(5 * lp(stems[p], 260, 2) / (np.abs(stems[p]).max() + 1e-9)), 180, 900, 1)
                stems[p] = stems[p] + h * np.sqrt((stems[p] ** 2).mean() / ((h ** 2).mean() + 1e-12)) * .42
            grp = sum(stems[p] for p in parts)
        l = lufs(grp); g = 10 ** ((-20 + lvl - l) / 20) if l > -69 else 0
        for p in parts:
            stems[p] *= g; done[p] = stems[p]
        grp = grp * g; dry += grp; hall += sh * grp; room += sr_ * grp
    if style in ("electronic", "house"):               # pads and keys breathe with the kick
        k = [e["t"] for e in events if e["inst"] == "synth-kick"]; duck = np.ones(N); n = int(.26 * SR); c = 1 - .5 * np.cos(np.linspace(0, np.pi / 2, n)) ** 1.5
        for t in k:
            i = int(t * SR); m = min(n, N - i); duck[i:i + m] = np.minimum(duck[i:i + m], c[:m])
        soft = sum((done[p] for p in done if roles[p] in ("pad", "comp", "bass")), np.zeros((2, N))); dry += soft * (duck - 1)
    wet = sum(np.vstack([sig.fftconvolve(hp(b[c], 190), ir[c])[:N] for c in range(2)])
              for b, ir in ((hall, make_ir(HALL.get(style, 1.4), 3, .020, .42)), (room, make_ir(.55, 7, .006, .6, .6))))
    x = dry + wet
    want = TILT.get(style, TILT["default"]); move = [0, 0, 0, 0]
    for _ in range(2):                                 # two gentle steps toward the style's band balance
        have = band_shares(x); step = [min(3.2, max(-3.2, .6 * (w - h))) for w, h in zip(want, have)]
        x = shelf(x, 110, step[0] - step[2], "low"); x = shelf(x, 2600, step[3] - step[2], "high")
        mid = min(2.5, max(-2.5, step[1] - step[2])); x = x + bp(x, 150, 450, 1) * (10 ** (mid / 20) - 1) * .8; move = [a + s for a, s in zip(move, step)]
    if curve:                                          # the energy table is also a slow fader ride
        t = np.arange(N) / SR; x = x * 10 ** (np.interp(t, [c[0] for c in curve], [c[1] for c in curve]) / 20)
    if style == "lofi":                                # worn tape: rounded top, slow pitch drift, faint crackle
        t = np.arange(N); src = t + 9 * np.sin(2 * np.pi * .55 * t / SR) + 2 * np.sin(2 * np.pi * 4.3 * t / SR)
        x = np.vstack([np.interp(src, t, c) for c in lp(x, 6500, 1)]); lvl = np.sqrt((x ** 2).mean())
        x = x + lp(bp((rng.random((2, N)) < 5 / SR) * rng.normal(0, 1, (2, N)), 900, 4500, 2), 5000, 2) * lvl * 1.6
    from pedalboard import Compressor, Limiter, Pedalboard
    x = x * 10 ** ((-18 - lufs(x)) / 20)
    x = Pedalboard([Compressor(-16, 1.8, 30, 250)])(x.astype("float32"), SR)
    x = x[:, :int(seconds * SR)]; n = x.shape[1]; t = np.arange(n) / SR
    tail = min(1.3, seconds * .14); x = x * np.minimum(1, t / .004) * np.sin(np.clip((seconds - .03 - t) / tail, 0, 1) * np.pi / 2) ** 1.5
    cut = 0.0
    for _ in range(4):
        x = x * 10 ** ((target - lufs(x)) / 20); tp = true_peak(x)
        if tp <= -1.5:
            break
        cut = max(cut, tp + 1.5); x = Pedalboard([Limiter(-1.9, 120)])(x.astype("float32"), SR)
    if (tp := true_peak(x)) > -1.5:
        x = x * 10 ** ((-1.5 - tp) / 20)
    return x, {k: v[:, :n] for k, v in done.items()}, {"lufs": round(lufs(x), 2), "true_peak": round(true_peak(x), 2), "limited_db": round(cut, 1), "eq_move": [round(m, 1) for m in move],
                                                       "sources": sorted(bank.used)}


def render(score, target=-16.0, seed=0, bank=None):
    return mix(perform(score, seed), score["seconds"], score["style"], seed, target, bank, ride(score))


def write(path, x):
    import soundfile as sf
    sf.write(str(path), x.T, SR, subtype="PCM_24")


def selftest():
    fails, skipped = [], []
    try:
        import numpy, scipy.signal, pedalboard  # noqa: F401,E401
    except ImportError as e:
        return {"status": "ok", "selftest": "render.py", "failures": [], "skipped": [f"numeric checks ({e.name} not installed)"]}
    t = np.arange(4 * SR) / SR; tone = np.vstack([np.sin(2 * np.pi * 997 * t)] * 2) * 10 ** (-23 / 20)
    if abs(lufs(tone) + 23) > .15:
        fails.append(f"loudness meter reads {lufs(tone):.2f} for a -23 LUFS tone")
    s = sibling("compose").make({"style": "electronic", "seconds": 6, "tries": 6}); ev = perform(s)
    hit = [e for e in ev if e["part"] == "dr-kick"][-1]
    if abs(hit["t"] - s["hit"]) > .002:
        fails.append(f"final kick {hit['t']:.3f} s, hit {s['hit']:.3f} s")
    if [e["t"] for e in ev] != [e["t"] for e in perform(s)]:
        fails.append("performance not reproducible")
    if len({round(e["t"] - e["at"], 4) for e in ev}) < 5:
        fails.append("no human timing")
    for i in ("synth-kick", "synth-clap", "synth-hat", "synth-bass", "synth-pluck", "synth-pad"):
        x = synth(i, {"synth-kick": "hard", "synth-bass": "bright"}.get(i, "sus"), 48, .7, .5, np.random.default_rng(1))
        if x.shape[0] != 2 or not np.isfinite(x).all() or np.abs(x).max() < .01:
            fails.append(i)
    try:
        x, stems, info = render(s)
        if abs(info["lufs"] + 16) > .6 or info["true_peak"] > -1.4 or abs(x.shape[1] / SR - 6) > .01:
            fails.append(f"render {info}")
    except FileNotFoundError as e:
        skipped.append(str(e))
    return {"status": "ok" if not fails else "fail", "selftest": "render.py", "failures": fails, "skipped": skipped}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("score", nargs="?"); ap.add_argument("--out", default="music.wav"); ap.add_argument("--lufs", type=float, default=-16.0)
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--stems"); ap.add_argument("--json", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = selftest(); print(json.dumps(res)); return 0 if res["status"] == "ok" else 1
    if not a.score:
        ap.error("score.json required")
    try:
        x, stems, info = render(json.loads(Path(a.score).read_text(encoding="utf-8")), a.lufs, a.seed)
    except FileNotFoundError as e:
        print(json.dumps({"status": "error", "errors": [str(e)]})); return 1
    write(a.out, x)
    if a.stems:
        Path(a.stems).mkdir(parents=True, exist_ok=True)
        for k, v in stems.items():
            write(Path(a.stems) / f"{k}.wav", v)
    print(json.dumps({"status": "ok", "wav": a.out} | info)); return 0


if __name__ == "__main__":
    sys.exit(main())
