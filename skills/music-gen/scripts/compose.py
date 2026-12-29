#!/usr/bin/env python3
"""Compose a score (notes as data, no sound) from a short brief. Standard library only, same seed = same score.

Harmony comes from phrase templates that end in a cadence, chords are voice-led by a shortest-path search,
the melody grows from one motif and is chosen from many candidates by a rule cost, and the arrangement follows
an energy table that ends on a real button. Data: references/styles.toon.

Usage:
  compose.py --style warm --seconds 8.5 [--hit 5.6] [--seed 1] [--option 0] [--cuts 2.1,4.0] [--out score.json] [--json]
  compose.py brief.toon --out score.json --json      (keys: style, seconds, hit, seed, option, cuts, bpm, key)
  compose.py --selftest [--json]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import random
import re
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SCALES = {"major": (0, 2, 4, 5, 7, 9, 11), "minor": (0, 2, 3, 5, 7, 8, 10)}
ROMANS = ("i", "ii", "iii", "iv", "v", "vi", "vii")
CHORD_RX = re.compile(r"(b|#)?([IViv]+)(o)?(maj9|maj7|add9|sus4|sus2|9|7|6)?(?:/([357]))?")
RANGE = {"piano": (60, 84), "violins": (62, 86), "flute": (65, 89), "glock": (72, 91), "marimba": (60, 84), "vibes": (60, 81),
         "epiano": (62, 84), "cellos": (48, 67), "clarinet": (55, 77), "horn": (50, 69), "harp": (62, 86), "pluck": (64, 86)}


def _load(name):
    for p in (SKILL.parent / "welcome" / "scripts" / "_toon.py", SKILL.parents[1] / "tools" / "_toon.py"):
        if p.is_file():
            spec = importlib.util.spec_from_file_location("_toon", p)
            mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            return mod.load(Path(name))
    raise SystemExit("TOON codec missing: install the sibling `welcome` skill")


_LIB = None


def library():
    global _LIB
    if _LIB is None:
        d = _load(SKILL / "references" / "styles.toon")
        _LIB = {"styles": {s["id"]: s for s in d["styles"]}, "prog": d["progressions"],
                "rhythms": {r["id"]: r["cells"].split("|") for r in d["rhythms"]}, "grooves": d["grooves"]}
    return _LIB


# ---------- harmony ----------
def parse_chord(sym, mode="major"):
    m = CHORD_RX.fullmatch(sym)
    if not m or m[2].lower() not in ROMANS:
        raise ValueError(f"unknown chord {sym}")
    acc, rom, dim, ext, inv = m.groups()
    root = SCALES[mode][ROMANS.index(rom.lower())] + {"b": -1, "#": 1, None: 0}[acc]
    third, fifth = (4 if rom.isupper() else 3), (6 if dim else 7)
    ivs = [0, third, fifth]
    if ext in ("sus4", "sus2"):
        ivs[1] = 5 if ext == "sus4" else 2
    ivs += {"7": [10], "9": [10, 14], "maj7": [11], "maj9": [11, 14], "add9": [14], "6": [9]}.get(ext, [])
    bass = {None: 0, "3": ivs[1], "5": ivs[2], "7": ivs[3] if len(ivs) > 3 else 10}[inv]
    return {"sym": sym, "root": root % 12, "ivs": ivs, "bass": (root + bass) % 12, "minor": rom.islower()}


def pcs(ch, key):
    return [(key + ch["root"] + i) % 12 for i in ch["ivs"]]


def scale_for(ch, key, mode):
    """Scale pitch classes, bent to the chord (raised 7th over V in minor, borrowed iv in major)."""
    s = {(key + d) % 12 for d in SCALES[mode]}
    for p in pcs(ch, key):
        if p not in s:
            s -= {(p + 1) % 12, (p - 1) % 12} - set(pcs(ch, key)); s.add(p)
    return s


def voicings(ch, key, n, lo, hi):
    cp = pcs(ch, key); need = {cp[1]} | ({cp[3]} if len(cp) > 3 else set())
    pool = [p for p in range(lo, hi + 1) if p % 12 in cp]
    out = []

    def walk(v, start):
        if len(v) == n:
            have = {p % 12 for p in v}
            if need <= have:
                gaps = [b - a for a, b in zip(v, v[1:])]
                cost = 3 * (n - len(have)) + sum(max(0, g - 9) + (4 if g < 3 and a < 60 else 0) for g, a in zip(gaps, v))
                cost += abs(sum(v) / n - (lo + hi) / 2) * .25 + (0 if cp[0] in have or cp[2] in have else 2)
                out.append((cost, tuple(v)))
            return
        for i in range(start, len(pool)):
            if v and pool[i] - v[-1] > 12:
                break
            walk(v + [pool[i]], i + 1)
    walk([], 0)
    return sorted(out)[:48]


def parallels(a, b):
    """Count parallel fifths and octaves between two chords given as equal-length pitch tuples."""
    bad = 0
    for i in range(len(a)):
        for j in range(i + 1, len(a)):
            x, y = (a[j] - a[i]) % 12, (b[j] - b[i]) % 12
            if x == y and x in (0, 7) and a[i] != b[i] and a[j] != b[j] and (b[i] - a[i]) * (b[j] - a[j]) > 0:
                bad += 1
    return bad


def lead_voices(chords, key, n=3, lo=52, hi=74):
    """Voice-lead all chords: shortest path over candidate voicings (movement, parallels, similar motion)."""
    basses = bass_line(chords, key)
    layers = [voicings(c, key, n, lo, hi) for c in chords]
    best = [(c, [v]) for c, v in layers[0]]
    for k in range(1, len(layers)):
        nxt = []
        for c, v in layers[k]:
            def step(p):
                u = p[1][-1]; mv = [y - x for x, y in zip(u, v)]
                full_u, full_v = (basses[k - 1],) + u, (basses[k],) + v
                cost = sum(abs(m) + (3 if abs(m) > 5 else 0) for m in mv) + 9 * parallels(full_u, full_v)
                return p[0] + c + cost + (4 if all(m > 0 for m in mv) or all(m < 0 for m in mv) else 0)
            p = min(best, key=step); nxt.append((step(p), p[1] + [v]))
        best = nxt
    return min(best)[1]


def bass_line(chords, key, lo=36):
    out = []
    for c in chords:
        p = lo + (key + c["bass"] - lo) % 12
        if out and abs(p + 12 - out[-1]) < abs(p - out[-1]) and p + 12 <= lo + 15:
            p += 12
        out.append(p)
    return out


# ---------- time ----------
def fit_grid(seconds, hit, bpm_range, cuts=(), bpm=None, beats=4):
    """bpm, start and beat count so that the final chord lands on `hit` and cuts sit near beats. Bars stay whole or half."""
    lo, hi = bpm_range; mid = (lo + hi) / 2; best = None
    for nb in range(2, 400, 1 if bpm else 2):
        b = bpm or 60 * nb / hit
        if not (lo * .94 <= b <= hi * 1.06):
            continue
        spb = 60 / b; start = hit - nb * spb
        if start < -1e-6 or start > (2 * spb if bpm else .02):
            continue
        off = [abs((c - start) / spb * 2 - round((c - start) / spb * 2)) * spb / 2 for c in cuts if c < hit]
        cost = 14 * (sum(off) / len(off) if off else 0) + abs(b - mid) / (hi - lo + 1) * .5 + (.35 if nb % 4 else 0) + (.15 if nb % 8 else 0) + 2 * start
        if best is None or cost < best[0]:
            best = (cost, b, max(0.0, start), nb)
    if best is None:
        b = min(max(60 * 4 / hit, lo), hi); nb = max(1, int(hit * b / 60)); best = (9, b, hit - nb * 60 / b, nb)
    return {"bpm": round(best[1], 4), "start": best[2], "beats": best[3], "cut_error": round((best[0]), 3)}


def marked_sections(nb, marks):
    """Sections that change where the picture changes: marks in beats, energy climbing from .45 to 1."""
    pts = [0.0]
    for m in sorted(round(m * 2) / 2 for m in marks):
        if m - pts[-1] >= 2 and nb - m >= 2:
            pts.append(m)
    n = len(pts); ends = pts[1:] + [nb]
    return [("theme" if i == 0 else "climax" if i == n - 1 and n > 2 else "lift", a, b, .45 if i == 0 else round(.62 + .38 * i / max(1, n - 1), 2)) for i, (a, b) in enumerate(zip(pts, ends))]


def sections(nb):
    """Energy table in beats. Something changes at least every 8 bars; the peak sits late, the break before it."""
    bars = nb / 4
    if bars <= 1:
        return [("rise", 0, nb, .8)]
    if bars < 6:
        a = nb // 2 // 2 * 2
        return [("theme", 0, a, .5), ("lift", a, nb, .8)]
    plan = [("intro", .14, .35), ("theme", .26, .55), ("lift", .22, .75), ("break", .13, .35), ("climax", .25, 1.0)]
    if bars < 11:
        plan = [("theme", .4, .45), ("lift", .25, .7), ("climax", .35, 1.0)]
    out, t = [], 0
    unit = 8 if bars >= 11 else 4
    for i, (n, share, e) in enumerate(plan):
        left = nb - t; later = len(plan) - i - 1
        ln = left if not later else max(unit, min(left - unit * later, round(nb * share / unit) * unit))
        out.append((n, t, t + ln, e)); t += ln
    return out


# ---------- melody ----------
def parse_cell(cell):
    """'r1 1 2 4' -> [(onset, length)] in beats."""
    t, out = 0, []
    for tok in cell.split():
        ln = int(tok.lstrip("r")) / 2
        if not tok.startswith("r"):
            out.append((t, ln))
        t += ln
    return out


def chord_at(chords, beat):
    for c in reversed(chords):
        if beat >= c["t"] - 1e-6:
            return c
    return chords[0]


def nearest(pool, x):
    return min(pool, key=lambda p: (abs(p - x), p))


def melody(chords, key, mode, nb, cells, lo, hi, rng, tries=90, final=True):
    """One motif, stated, answered and developed. Returns [(beat, dur, midi)] ending on the final chord at beat nb."""
    end_ch = {"t": nb, "root": 0, "ivs": [0, 4 if mode == "major" else 3, 7], "bass": 0}
    best = None
    for _ in range(tries):
        a, b = rng.sample(cells, 2) if len(cells) > 1 else (cells[0], cells[0])
        mot = parse_cell(a); alt = parse_cell(b)
        shape = [0] + [rng.choice((-2, -1, -1, 1, 1, 2, 3, -3)) for _ in range(7)]
        peak_at = rng.uniform(.55, .78); base = rng.uniform(.18, .42); top = rng.uniform(.72, .98)
        notes = []; nbar = max(1, math.ceil(nb / 4))
        for bar in range(nbar):
            pos = bar % 4; cell = mot if pos in (0, 1) or (pos == 2 and rng.random() < .4) else alt
            last = bar == nbar - 1 or pos == 3
            if last and nbar > 1:
                cell = [(0, 1.5), (1.5, .5), (2, 2)] if rng.random() < .5 else [(0, 1), (1, 1), (2, 2)]
            x = (bar + .3) / nbar; arch = base + (top - base) * max(0, 1 - abs(x - peak_at) / (peak_at if x < peak_at else 1.15 - peak_at)) ** .9
            target = lo + arch * (hi - lo); prev = None
            for i, (o, ln) in enumerate(cell):
                t = bar * 4 + o
                if t >= nb - .01:
                    break
                c = chord_at(chords, t); tones = [p for p in range(lo, hi + 1) if p % 12 in pcs(c, key)[:4]]
                sc = [p for p in range(lo, hi + 1) if p % 12 in scale_for(c, key, mode)]
                if prev is None:
                    prev_note = notes[-1][2] if notes else target
                    p = nearest(tones, .55 * target + .45 * prev_note)
                else:
                    j = sc.index(nearest(sc, prev)); p = sc[min(len(sc) - 1, max(0, j + shape[i % 8]))]
                    if o % 1 == 0 and (o % 2 == 0 or ln >= 1):
                        p = nearest(tones, p)
                notes.append([t, min(ln, nb - t), p]); prev = p
        if not notes or len(notes) < 2 and not final:
            continue
        if final:
            tones = [p for p in range(lo, hi + 1) if (p - key) % 12 in (0, end_ch["ivs"][1])]
            f = nearest(tones, notes[-1][2]); sc = [p for p in range(lo, hi + 1) if p % 12 in scale_for(chord_at(chords, notes[-1][0]), key, mode)]
            step = [p for p in sc if 1 <= abs(p - f) <= 2]
            if step:
                notes[-1][2] = nearest(step, notes[-1][2])
            notes.append([nb, 4, f])
        cost = melody_cost(notes, chords, key, lo, hi, nb)
        if best is None or cost < best[0]:
            best = (cost, notes)
    return [tuple(n) for n in best[1]], round(best[0], 2)


def melody_cost(notes, chords, key, lo, hi, nb):
    p = [n[2] for n in notes]; iv = [b - a for a, b in zip(p, p[1:])]
    cost = 0.0
    for i, d in enumerate(iv):
        a = abs(d)
        cost += .8 if a == 0 else 0 if a <= 2 else .5 if a <= 4 else 1.2 if a <= 7 else 3 if a <= 9 else 7
        if a in (6, 11, 10):
            cost += 3
        if a > 4 and i + 1 < len(iv) and (iv[i + 1] * d > 0 or abs(iv[i + 1]) > 4):
            cost += 1.6
    for a, b, c in zip(p, p[1:], p[2:]):
        cost += 2 if a == b == c else 0
    cost /= max(1, len(iv)) / 6
    top = max(p); where = [notes[i][0] / nb for i, x in enumerate(p) if x == top]
    cost += 1.2 * (len(where) - 1) + 4 * max(0, abs(where[0] - .66) - .18)
    span = top - min(p); cost += max(0, span - 14) * .7 + max(0, 5 - span) * .9
    cost += 1.0 * sum(1 for t, ln, x in notes[:-1] if t % 2 == 0 and ln >= 1 and x % 12 not in pcs(chord_at(chords, t), key))
    if len(iv) and abs(iv[-1]) > 2:
        cost += 2.5
    return cost + .4 * max(0, 3 - len(set(iv)))


# ---------- arrangement ----------
class Score:
    def __init__(self):
        self.parts = {}

    def add(self, part, inst, art, role, beat, dur, midi, vel, pan=0.0):
        p = self.parts.setdefault(part, {"inst": inst, "art": art, "role": role, "notes": []})
        p["notes"].append([round(beat, 4), round(max(.05, dur), 4), int(midi), round(min(1, max(.05, vel)), 3), round(pan, 2)])


FIGURES = {  # broken-chord figures: (beat in 2-beat cell, index into [bass, bass+oct, voices...]) for calm / full
    "rolling": ([(0, 0), (.5, 2), (1, 3), (1.5, 4)], [(0, 0), (.5, 2), (1, 3), (1.5, 2)]),
    "broad": ([(0, 0), (1, 3)], [(0, 0), (.5, 2), (1, 4), (1.5, 3)]),
    "waltzing": ([(0, 0), (.5, 3), (1, 2), (1.5, 4)], [(0, 0), (.5, 3), (1, 4), (1.5, 3)]),
    "sparse": ([(0, 0), (1.5, 3)], [(0, 0), (1, 3), (1.5, 4)]),
}


def energy(secs, beat):
    for n, a, b, e in secs:
        if a <= beat < b:
            return n, e
    return secs[-1][0], secs[-1][3]


def groove(S, lib, style, secs, nb, rng, last_fill=True):
    kit = {"cajon-low": ("cajon", "low"), "cajon-high": ("cajon", "high"), "rim": ("snare", "rim"), "ride": ("cymbal", "hit"), "hihat": ("hihat", "closed"),
           "kick-soft": ("synth-kick", "soft"), "kick": ("synth-kick", "hard"), "snare-lofi": ("snare", "hit"), "clap-e": ("synth-clap", "hit"), "hat-e": ("synth-hat", "closed")}
    rows = [g for g in lib["grooves"] if g["style"] == style]
    for bar in range(math.ceil(nb / 4)):
        plan = []                                      # which pattern plays on each of the four beats; a section may start inside a bar
        for q in range(4):
            name, e = energy(secs, bar * 4 + q); lvl = 0 if name in ("intro", "break") or e < .42 else 1 if e < .6 else 2 if e < .95 else 3
            plan.append(({g["piece"]: g for g in rows if g["level"] <= lvl}, e))
        fill = last_fill and bar * 4 + 4 >= nb and nb >= 8
        for piece in {p: 0 for c, _ in plan for p in c}:
            inst, art = kit.get(piece, (piece, "down" if piece == "shaker" else "hit"))
            for s in range(16):
                chosen, e = plan[s // 4]; ch = chosen[piece]["grid"][s] if piece in chosen else "."; t = bar * 4 + s / 4
                if ch == "." or t >= nb or (fill and s >= 12 and piece.startswith("kick")):
                    continue
                a = "up" if piece == "shaker" and s % 4 == 2 else art
                S.add(f"dr-{piece}" + ("-up" if a == "up" else ""), inst, a, "drums", t, .25, 60, int(ch) / 9 * (.72 + .28 * e), {"shaker": .3, "hihat": .22, "hat-e": .22, "tamb": -.3, "conga": -.25, "tom": -.15, "ride": .3}.get(piece, 0))


def comp(S, style, fig, chords, voic, bass, secs, nb, rng, lead=""):
    """Accompaniment: broken chords, stabs or ostinato, bass and sustained voices, by style family and energy."""
    mallet = "harp" if lead == "marimba" else "marimba"             # nobody accompanies himself
    for k, c in enumerate(chords):
        t0, ln = c["t"], c["len"]; name, e = energy(secs, t0); v = voic[k]; b = bass[k]
        nxt = bass[k + 1] if k + 1 < len(bass) else bass[0]
        quiet = name in ("intro", "break")
        if style in ("warm", "film", "ambient"):
            f = FIGURES[fig][0 if e < .6 else 1]; tone = [b, b + 12, *v]
            if style != "ambient" or k % 2 == 0 or e > .5:
                for cell in range(int(ln // 2) or 1):
                    for o, i in f:
                        if t0 + cell * 2 + o < min(nb, t0 + ln) - .01:
                            S.add("piano-left", "piano", "sus", "comp", t0 + cell * 2 + o, 2 - o, tone[min(i, len(tone) - 1)], .34 + .26 * e + (.07 if o == 0 else 0), -.12)
            if e >= .45 and style != "ambient" or e >= .7:
                for part, p, pan in (("violas", v[1], .22), ("cellos", v[0], .34)):
                    S.add(f"{part}-pad", part, "sus", "pad", t0, ln, p, .30 + .34 * e, pan)
                if e >= .62:
                    S.add("violins-pad", "violins", "sus", "pad", t0, ln, v[2] + (12 if v[2] < 64 else 0), .28 + .32 * e, -.32)
                    S.add("bass-pad", "bass", "sus", "bass", t0, ln, b if b >= 28 else b + 12, .30 + .30 * e, .12)
            if style == "film" and e >= .5 and k % 2 == 1:
                for i, p in enumerate(sorted({*v, v[0] + 12})):
                    S.add("harp", "harp", "sus", "color", t0 + ln - 1 + i * .25, 1.5, p + 12, .26 + .2 * e, .3)
        elif style == "playful":
            for h in range(int(ln * 2)):
                t = t0 + h / 2
                if t >= nb:
                    break
                if fig != "pizz" or e > .6:
                    S.add("mallets", mallet, "sus", "comp", t, .5, (v[0], v[1], v[2], v[1])[h % 4] + (12 if v[0] < 55 else 0), .34 + .2 * e + (.1 if h % 4 == 0 else 0), .25)
                if h % 2 == 0:
                    S.add("bass", "bass", "pizz", "bass", t, .8, b + (0 if h % 4 == 0 else 7 if (b + 7) % 12 in {p % 12 for p in v} else 12), .5 + .3 * e, .05)
                elif not quiet:
                    for part, p, pan in (("violas", v[1], .2), ("violins", v[2] + (12 if v[2] < 62 else 0), -.3)):
                        S.add(f"{part}-pizz", part, "pizz", "comp", t, .4, p, .36 + .28 * e, pan)
                if fig == "strum" and h % 4 in (0, 3) and not quiet:
                    for i, p in enumerate(v):
                        S.add("strum", "strum", "sus", "comp", t + i * .02, 1, p, .34 + .22 * e, -.25)
        elif style in ("lofi", "jazz"):
            hits = {"late": (0, 2.5), "push": (0, 1.5), "sparse": (0,), "comp": (.67, 2)}.get(fig, (0, 2))
            for j, h in enumerate(hits):
                if t0 + h < min(nb, t0 + ln):
                    for i, p in enumerate(v):
                        S.add("keys", "epiano" if style == "lofi" else "piano", "sus", "comp", t0 + h + (.03 * i if style == "lofi" else 0), min(ln - h, 2.4 if style == "lofi" else .9), p, .36 + .2 * e - .05 * j, -.12)
            if style == "jazz":
                walk = [b, b + (4 if not c["minor"] else 3), b + 7, nxt + rng.choice((-1, 1, 2))]
                for q in range(int(ln)):
                    if t0 + q < nb:
                        S.add("bass", "bass", "pizz", "bass", t0 + q, .95, (walk if ln >= 4 else [walk[0], walk[3]])[q % 4], .56 + .24 * e, .05)
            else:
                for o, g in ((0, 1), (2.5, .75)):
                    if t0 + o < min(nb, t0 + ln) and not (quiet and o):
                        S.add("bass", "synth-bass", "round", "bass", t0 + o, 1.8 if not o else 1.2, b, (.5 + .28 * e) * g)
                if e > .65:
                    S.add("violas-pad", "violas", "sus", "pad", t0, ln, v[1], .3 + .2 * e, .3)
        elif style in ("electronic", "house", "funk", "trap"):
            inst = {"electronic": "synth-pluck", "house": "epiano", "funk": "epiano", "trap": "piano"}[style]
            pat = {"pulse": [h / 2 for h in range(8)], "offbeat": [.5, 1.5, 2.5, 3.5], "gate": [0, .75, 1.5, 2.25, 3], "stab": [0, .75, 2.5], "late": [.5, 1.75, 3.25], "push": [0, 1.5, 3], "sparse": [0, 2], "broad": [0]}[fig]
            for h in pat:
                if h < ln and t0 + h < nb:
                    ps = [v[int(h * 2) % 3]] if fig == "pulse" else v
                    for i, p in enumerate(ps):
                        S.add("keys", inst, "sus", "comp", t0 + h, {"trap": 1.6, "electronic": .4}.get(style, .3), p + (12 if p < 57 else 0), .4 + .24 * e, (i - 1) * .25)
            bp = {"electronic": [(0, .45), (.5, .45), (1, .45), (1.5, .45), (2, .45), (2.5, .45), (3, .45), (3.5, .45)], "house": [(.5, .4), (1.5, .4), (2.5, .4), (3.25, .3), (3.5, .4)],
                  "funk": [(0, .5), (.75, .2), (1.5, .4), (2.5, .4), (3.25, .2), (3.5, .3)], "trap": [(0, 2.2), (2.75, 1)]}[style]
            if not quiet or style == "trap":
                for j, (o, d) in enumerate(bp):
                    if o < ln and t0 + o < nb:
                        up = 12 if style == "funk" and j in (1, 4) or style == "house" and j == 3 else 0
                        S.add("bass", "synth-bass", "sub" if style == "trap" else "bright", "bass", t0 + o, d, b + up, .55 + .3 * e - (.12 if j % 2 else 0))
            if e >= .5 or quiet:
                for i, p in enumerate(v):
                    S.add("pad", "synth-pad", "sus", "pad", t0, ln, p, .3 + .25 * e, (i - 1) * .4)
        elif style == "advert":
            for h in range(int(ln * 2)):
                t = t0 + h / 2
                if t >= nb:
                    break
                if fig == "drive" or h % 2 == 0:
                    for i, p in enumerate(v if h % 8 == 0 else v[1:] if h % 2 == 0 else v[:1]):
                        S.add("piano-chords", "piano", "sus", "comp", t, .48, p, .36 + .26 * e + (.1 if h % 8 in (0, 3, 6) else 0), -.1)
                if h % 2 and fig != "drive" or e > .7:
                    S.add("pizz", "violas", "pizz", "comp", t, .3, v[h % 3] + (12 if v[h % 3] < 58 else 0), .34 + .26 * e, .28)
            if not quiet:
                for o, d in ((0, 1.4), (1.5, .5), (2, 1.4), (3.5, .45)):
                    if o < ln and t0 + o < nb:
                        S.add("bass", "synth-bass", "round", "bass", t0 + o, d, b, .52 + .3 * e)
            if e >= .62:
                for part, p, pan in (("violins", v[2] + (12 if v[2] < 64 else 0), -.32), ("violas", v[1], .2), ("cellos", v[0], .34)):
                    S.add(f"{part}-pad", part, "sus", "pad", t0, ln, p, .28 + .32 * e, pan)
        else:  # cinematic
            step = .5 if e < .7 or fig == "pulse" else .25
            pat = [0, 0, 1, 0, 2, 0, 1, 0]
            for h in range(int(ln / step)):
                t = t0 + h * step
                if t >= nb:
                    break
                if fig == "gallop" and step == .25 and h % 4 == 1:
                    continue
                acc = .14 if h % (2 / step) == 0 else 0
                S.add("cellos-spic", "cellos", "spic", "comp", t, step * .8, [b + 12, v[0], v[1]][pat[h % 8]], .36 + .34 * e + acc, .32)
                if e > .5:
                    S.add("violas-spic", "violas", "spic", "comp", t, step * .8, [v[0], v[1], v[2]][pat[(h + 2) % 8]], .30 + .34 * e + acc, .15)
            S.add("bass-pad", "bass", "sus", "bass", t0, ln, b if b >= 28 else b + 12, .36 + .4 * e, .12)
            if e >= .5:
                for part, p, pan in (("violins", v[2] + 12 if v[2] < 66 else v[2], -.32), ("cellos", v[0], .34)):
                    S.add(f"{part}-pad", part, "sus", "pad", t0, ln, p, .30 + .42 * e, pan)
            if e >= .75:
                S.add("horn-pad", "horn", "sus", "pad", t0, ln, nearest([p for p in range(48, 66) if p % 12 in {x % 12 for x in v}], 57), .34 + .4 * e, -.15)
                if ln >= 2:
                    S.add("timpani", "timpani", "hit", "drums", t0, 2, 36 + (b % 12), .45 + .4 * e, .1)


def lead_part(S, style, lead, mel, secs, nb, chords, key, mode):
    inst = {"pluck": "synth-pluck"}.get(lead, lead)
    for t, d, p in mel:
        name, e = energy(secs, min(t, nb - .01))
        if style == "playful" and t >= nb:
            d = 1.25                                   # a light ending is short; nobody holds the last note alone
        if name == "break" and style in ("electronic", "house", "trap", "funk"):
            continue
        S.add("lead", inst, "sus", "lead", t, d * (.98 if inst in ("violins", "cellos", "flute", "clarinet", "horn") else 1), p, .5 + .34 * e, {"violins": -.2, "cellos": .2, "horn": -.15, "flute": .1, "glock": .2}.get(lead, 0))
        if inst == "piano" and e >= .7 and d >= 1 and t < nb:
            under = [q for q in range(p - 9, p - 2) if q % 12 in pcs(chord_at(chords, t), key)]
            if under:
                S.add("lead", inst, "sus", "lead", t, d, under[-1], .36 + .22 * e)
        if e >= .95 and style in ("warm", "advert", "cinematic", "film") and lead != "violins" and nb >= 24:
            S.add("violins-lead", "violins", "sus", "double", t, d, p + (12 if p < 67 else 0), .42 + .36 * e, -.28)
        if e >= .95 and style in ("playful", "advert") and lead != "glock" and t % 2 == 0:
            S.add("glock-lead", "glock", "sus", "double", t, d, p + (12 if p < 79 else 0), .3 + .2 * e, .25)


def button(S, style, lead, key, mode, nb, voic, secs, mel):
    """The ending: everything lands on the hit, the last motif note on top, then two quiet echoes while it rings."""
    e = max(.5, secs[-1][3]); third = 4 if mode == "major" else 3; root = 36 + (key - 36) % 12
    ch = [p for p in range(50, 77) if (p - key) % 12 in (0, third, 7)]
    acoustic = style in ("warm", "film", "advert", "ambient", "cinematic", "playful")
    if style in ("warm", "film", "advert", "ambient", "trap", "jazz"):
        for i, p in enumerate([root, root + 12, root + 19, root + 24, root + 24 + third, root + 31]):
            S.add("piano-left", "piano", "sus", "comp", nb + i * .017, 8, p, .44 + .26 * e - .02 * i, -.1)
    if style in ("lofi", "house", "funk", "electronic"):
        for i, p in enumerate((root + 24, root + 24 + third, root + 31, root + 35 if mode == "major" else root + 34, root + 38)):
            S.add("keys", "epiano", "sus", "comp", nb + i * .04, 6, p, .5, (i - 2) * .15)
        S.add("bass", "synth-bass", "sub" if style != "funk" else "round", "bass", nb, 3, root, .7)
    if acoustic and style != "playful" and (e >= .6 or style == "cinematic"):
        lo = voic[-1]
        for part, target, pan in (("violins", lo[2] + 12 if lo[2] < 66 else lo[2], -.32), ("violas", lo[1], .2), ("cellos", lo[0], .34)):
            S.add(f"{part}-pad", part, "sus", "pad", nb, 6, nearest(ch + [p + 12 for p in ch], target), .34 + .34 * e, pan)
        S.add("bass-pad", "bass", "sus", "bass", nb, 6, root if root >= 28 else root + 12, .36 + .3 * e, .12)
    if style == "playful":
        for part, art, p in (("marimba", "sus", root + 24), ("violins", "pizz", root + 36 + third), ("violas", "pizz", root + 31), ("bass", "pizz", root)):
            S.add(part if art == "sus" else f"{part}-pizz" if part != "bass" else "bass", part, art, "comp", nb, 1.5, p, .72)
        S.add("dr-claps", "claps", "hit", "drums", nb, .5, 60, .8); S.add("triangle", "triangle", "hit", "color", nb, 3, 60, .4, .3)
    if style == "cinematic":
        S.add("horn-pad", "horn", "sus", "pad", nb, 6, nearest([p for p in ch if p < 66], 58), .8, -.15)
        S.add("dr-bassdrum", "bassdrum", "hit", "drums", nb, 3, 60, 1); S.add("timpani", "timpani", "hit", "drums", nb, 4, root, 1, .1)
        S.add("crash", "crash", "hit", "drums", nb, 5, 60, .6, -.1)
    if style in ("electronic", "house", "trap", "funk"):
        S.add("dr-kick", "synth-kick", "hard", "drums", nb, .5, 60, 1); S.add("crash", "cymbal", "hit", "drums", nb, 5, 60, .4, -.1)
    if style in ("warm", "advert", "film") and e >= .7 and nb >= 8:
        S.add("shimmer", "triangle", "hit", "color", nb, 3, 60, .28, .35)
    f = mel[-1][2]; up = [p for p in range(f + 3, f + 13) if (p - key) % 12 in (7, 2, 0)]
    if style not in ("cinematic", "playful", "trap", "house") and up:
        inst = {"pluck": "synth-pluck", "violins": "harp", "cellos": "harp", "flute": "harp", "clarinet": "piano", "horn": "piano"}.get(lead, lead)
        S.add("echo", inst, "sus", "echo", nb + 1.5, 4, up[0], .3, .2); S.add("echo", inst, "sus", "echo", nb + 2.5, 4, up[-1], .22, -.1)


def transitions(S, style, secs, nb):
    big = style in ("cinematic", "advert", "electronic", "house", "warm", "film")
    for n, a, b, e in secs[1:] + [("end", nb, nb, 1)]:
        if a >= 4 and big and (e >= .7):
            S.add("swell", "cymbal", "swell2", "swell", a, 1, 60, {"cinematic": .7, "warm": .22, "film": .16}.get(style, .36))
    if style in ("warm", "film") and nb >= 24:
        for n, a, b, e in secs:
            if n == "climax":
                S.add("chimes", "chimes", "rise", "color", max(0, a - 1), 3, 60, .2, .3)


# ---------- whole piece ----------
def make(brief):
    lib = library(); sid = brief.get("style", "warm")
    if sid not in lib["styles"]:
        raise ValueError(f"unknown style {sid}; known: {', '.join(lib['styles'])}")
    st = lib["styles"][sid]; opt = int(brief.get("option", 0)); seed = int(brief.get("seed", 1))
    take = int(brief.get("take", 0))                     # same plan (harmony, key, instruments), another melody
    rng = random.Random(f"{sid}-{seed}-{opt}-{take}")
    seconds = float(brief["seconds"]); lo, hi = (float(x) for x in st["bpm"].split())
    ring = min(3.2, max(1.4, seconds * .32)) if seconds < 14 else 3.0
    hit = float(brief.get("hit") or seconds - ring)
    if not 0.8 <= hit <= seconds - .5:
        raise ValueError("hit must leave at least 0.8 s before it and 0.5 s after it")
    grid = fit_grid(seconds, hit, (lo, hi), brief.get("cuts") or (), brief.get("bpm"))
    nb = grid["beats"]; mode = brief.get("mode") or st["mode"]
    keys = [int(k) for k in str(st["key"]).split()]; key = int(brief["key"]) % 12 if brief.get("key") is not None else keys[(opt + seed - 1) % len(keys)]
    leads, figs = st["leads"].split(), st["figures"].split()
    lead, fig = brief.get("lead") or leads[opt % len(leads)], brief.get("figure") or figs[(opt + seed - 1) % len(figs)]
    marks = [(m - grid["start"]) * grid["bpm"] / 60 for m in brief.get("marks") or []]
    secs = marked_sections(nb, marks) if marks else sections(nb); hr = 2 if nb <= 16 else 4
    prog = lambda role: [p["chords"].split() for p in lib["prog"] if p["harmony"] == st["harmony"] and p["role"] == role]
    opens, lifts, rests, cads = prog("open"), prog("lift") or prog("open"), prog("rest") or prog("open"), prog("cadence")
    main_open = opens[(opt + seed - 1) % len(opens)]; lift = lifts[(opt + seed) % len(lifts)]; cad = cads[(opt + seed - 1) % len(cads)]
    chords = []
    for name, a, b, e in secs:
        seq = {"lift": lift, "break": rests[opt % len(rests)]}.get(name, main_open); t = a; i = 0
        while t < b - .01:
            ln = min(hr, b - t); chords.append({"t": t, "len": ln, **parse_chord(seq[i % len(seq)], mode)}); t += ln; i += 1
    if nb >= 4:
        n = min(2, len(chords) - (1 if len(chords) > 2 else 0))
        for c, sym in zip(chords[-n:], cad[-n:]):
            c.update(parse_chord(sym, mode))
    voic = lead_voices(chords, key, 3, *((57, 79) if sid in ("electronic", "house", "funk") else (50, 71)))
    bass = bass_line(chords, key, 28 if sid in ("trap",) else 33)
    r = RANGE[lead]; mel, cost = melody(chords, key, mode, nb, lib["rhythms"][st["rhythm"]], *r, rng, tries=int(brief.get("tries", 90)))
    S = Score()
    comp(S, sid, fig, chords, voic, bass, secs, nb, rng, lead); lead_part(S, sid, lead, mel, secs, nb, chords, key, mode)
    if sid not in ("warm", "film"):
        groove(S, lib, sid, secs, nb, rng)
    transitions(S, sid, secs, nb); button(S, sid, lead, key, mode, nb, voic, secs, mel)
    return {"style": sid, "option": opt, "seed": seed, "take": take, "seconds": seconds, "bpm": grid["bpm"], "start": round(grid["start"], 4), "beats": nb, "hit": hit,
            "key": key, "mode": mode, "swing": st["swing"], "lead": lead, "figure": fig, "melody_cost": cost,
            "sections": [{"name": n, "from": a, "to": b, "energy": e} for n, a, b, e in secs],
            "chords": [{"t": c["t"], "len": c["len"], "sym": c["sym"]} for c in chords], "voices": [list(v) for v in voic], "bass": bass,
            "melody": [list(n) for n in mel], "parts": S.parts}


def beat_times(score):
    spb = 60 / score["bpm"]
    return [round(score["start"] + i * spb, 4) for i in range(int((score["seconds"] - score["start"]) / spb) + 1)]


def check(score):
    """Rule check of a finished score: hard errors and soft notes."""
    err, note = [], []
    key, mode = score["key"], score["mode"]; v = [tuple([b, *x]) for b, x in zip(score["bass"], score["voices"])]
    par = sum(parallels(a, b) for a, b in zip(v, v[1:]))
    if par:
        note.append(f"{par} parallel fifths or octaves")
    m = score["melody"]; last = m[-1][2]
    if (last - key) % 12 not in (0, 4 if mode == "major" else 3):
        err.append("melody does not end on the tonic chord")
    if abs(m[-1][0] - score["beats"]) > 1e-6:
        err.append("last melody note is not on the hit")
    if max(abs(b[2] - a[2]) for a, b in zip(m, m[1:])) > 12:
        err.append("melody leap over an octave")
    if not any(p["role"] == "bass" for p in score["parts"].values()) and score["style"] != "ambient" and score["beats"] >= 16:
        err.append("no bass part")
    for n, p in score["parts"].items():
        bad = [x for x in p["notes"] if x[2] < 21 or x[2] > 108 or x[1] <= 0 or x[0] < 0]
        if bad:
            err.append(f"{n}: {len(bad)} notes out of range")
    return {"status": "ok" if not err else "fail", "errors": err, "notes": note}


def selftest():
    fails = []
    if pcs(parse_chord("V7"), 0) != [7, 11, 2, 5] or parse_chord("VI", "minor")["root"] != 8 or parse_chord("I/3")["bass"] != 4:
        fails.append("chord parsing")
    if parallels((48, 55, 64), (50, 57, 65)) != 1 or parallels((48, 55, 64), (47, 55, 62)):
        fails.append("parallel check")
    lib = library()
    for p in lib["prog"]:
        for c in p["chords"].split():
            parse_chord(c)
    for g in lib["grooves"]:
        if len(g["grid"]) != 16 or g["style"] not in lib["styles"]:
            fails.append(f"groove {g['style']}/{g['piece']}")
    for sid in lib["styles"]:
        s = make({"style": sid, "seconds": 8.5, "tries": 12}); c = check(s)
        if c["status"] != "ok":
            fails.append(f"{sid}: {c['errors']}")
        if abs(s["start"] + s["beats"] * 60 / s["bpm"] - s["hit"]) > .002:
            fails.append(f"{sid}: hit off the grid")
    if make({"style": "warm", "seconds": 20, "tries": 8}) != make({"style": "warm", "seconds": 20, "tries": 8}):
        fails.append("not reproducible")
    return {"status": "ok" if not fails else "fail", "selftest": "compose.py", "failures": fails}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("brief", nargs="?"); ap.add_argument("--style"); ap.add_argument("--seconds", type=float); ap.add_argument("--hit", type=float)
    ap.add_argument("--seed", type=int); ap.add_argument("--option", type=int); ap.add_argument("--cuts"); ap.add_argument("--bpm", type=float)
    ap.add_argument("--out"); ap.add_argument("--json", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = selftest()
    else:
        b = (_load(a.brief) if a.brief.endswith(".toon") else json.loads(Path(a.brief).read_text(encoding="utf-8"))) if a.brief else {}
        b |= {k: v for k, v in vars(a).items() if k in ("style", "seconds", "hit", "seed", "option", "bpm") and v is not None}
        if a.cuts:
            b["cuts"] = [float(x) for x in a.cuts.split(",")]
        try:
            s = make(b)
        except (ValueError, KeyError) as e:
            print(json.dumps({"status": "error", "errors": [str(e)]})); return 1
        if a.out:
            Path(a.out).write_text(json.dumps(s), encoding="utf-8")
        res = check(s) | {k: s[k] for k in ("style", "bpm", "beats", "hit", "key", "mode", "lead", "figure", "melody_cost")} | {
            "chords": " ".join(c["sym"] for c in s["chords"]), "parts": {k: len(p["notes"]) for k, p in s["parts"].items()}, "out": a.out}
    print(json.dumps(res, ensure_ascii=False) if a.json else json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
