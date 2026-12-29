#!/usr/bin/env python3
"""Finds the time of every letter in a recording and the best places to borrow a sound from.

  letters.py align rec.wav words.json --out letters.json     letter times (no model, no download; about 5 s for 45 s of speech)
  letters.py find letters.json "yemyeşil" --near 38.4        ranked source pieces for a wanted word, from the same speaker

`words.json` is a word list with times: [[start, end, "word", confidence], ...] (check.py words writes it).
How it works: every spelled letter is one sound (Turkish, Spanish, Italian, Finnish...). A small model of this one voice trains itself on
the recording, starting from the word times. Foreign words need a spelling as heard: --say '{"hyde":"hayd","park":"park"}'.
Never trust a letter edge inside a word the speaker said wrong: pass those spans with --skip 37.6-41.3."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

SR, HOP = 16000, 80                                      # 5 ms steps
FPS = SR / HOP
VOWELS = "aeıioöuüâîûáéíóúàèìòùäå"
CLASS = {**{c: "V" for c in VOWELS}, **{c: "N" for c in "mnñ"}, **{c: "L" for c in "lrywj"}, **{c: "S" for c in "sşzßx"}, "ç": "S",
         **{c: "F" for c in "fvh"}, **{c: "P" for c in "ptkq"}, **{c: "B" for c in "bdgc"}, "_": "_"}
TYPICAL_MS = {"V": 75, "N": 55, "L": 42, "S": 85, "F": 60, "P": 70, "B": 50}
# what a sound class looks like before the voice is known: level, high against low, low band (all relative to the recording)
START = {"V": (.8, -.5, .6), "N": (.1, -1, .7), "L": (.4, -.6, .5), "S": (-.1, 2, -1), "F": (-.4, .6, -.4), "P": (-1.2, .5, -1.1),
         "B": (-.6, -.2, 0), "_": (-1.8, .2, -1.6)}
MAX_LEN = 60                                             # a letter is at most 300 ms


def spell(word, say=None):
    """letters as sounds: lower case by Turkish rules, silent ğ dropped, foreign words from the `say` list"""
    w = re.sub(r"[^\w]", "", word.replace("I", "ı").replace("İ", "i").lower()); w = re.sub(r"[\d_]", "", w); say = say or {}
    for k in sorted(say, key=len, reverse=True):
        if w.startswith(k.lower()):
            w = say[k].lower() + w[len(k):]; break
    return [c for c in w if c != "ğ" and c in CLASS]


def features(x):
    import librosa
    import numpy as np
    m = librosa.power_to_db(librosa.feature.melspectrogram(y=x, sr=SR, n_fft=400, hop_length=HOP, win_length=320, n_mels=40, fmin=60, fmax=7800) + 1e-8)
    c = librosa.feature.mfcc(S=m, n_mfcc=13); a = np.vstack([c, librosa.feature.delta(c, width=9)]); z = lambda v: (v - v.mean()) / (v.std() + 1e-6)
    return ((a - a.mean(1, keepdims=True)) / (a.std(1, keepdims=True) + 1e-6)).T, np.stack([z(m.max(0)), z(m[28:].mean(0) - m[:12].mean(0)), z(m[:6].mean(0))], 1)


def align(x, words, say=None, rounds=8, slack=.15):
    """[(letter, word index, start, end)]; `_` is silence. Trains one Gaussian per letter, shrunk to its class, eight times over"""
    import numpy as np
    A, B = features(x); T = len(A); seq = [("_", None)]
    for i, w in enumerate(words): seq += [(c, i) for c in spell(w[2], say)] + [("_", None)]
    n = len(seq); ph = [s[0] for s in seq]; lo, hi = np.zeros(n, int), np.full(n, T); known = [k for k in range(n) if seq[k][1] is not None]
    if not known: raise ValueError("no spelled word in the word list")
    for k in range(n):
        a = k if seq[k][1] is not None else max([j for j in known if j < k], default=None); b = k if seq[k][1] is not None else min([j for j in known if j > k], default=None)
        lo[k] = 0 if a is None else max(0, int((words[seq[a][1]][0 if a == k else 1] - slack) * FPS)); hi[k] = T if b is None else min(T, int((words[seq[b][1]][1 if b == k else 0] + slack) * FPS))
    short = np.array([0 if p == "_" else 5 if CLASS[p] == "V" else 4 for p in ph]); d_ = np.arange(1, MAX_LEN + 1)
    usual = {c: -3 * (np.log(d_ * 5 / m) / .45) ** 2 / 2 for c, m in TYPICAL_MS.items()}
    kinds = sorted(set(ph)); col = np.array([kinds.index(p) for p in ph]); first = np.stack([-((B - np.array(START[CLASS[p]])) ** 2).sum(1) for p in kinds], 1); em = (first / 1.2)[:, col]
    low = -1e18
    for r in range(rounds):
        cs = np.vstack([np.zeros(n), np.cumsum(em, 0)]); prev = np.full(T + 1, low); prev[0] = 0; back = []
        for k in range(n):
            a0, b0, m = lo[k], hi[k], short[k]; best = np.full(T + 1, low)
            if ph[k] == "_":                             # silence: any length, also none
                v = prev[a0:b0 + 1] - cs[a0:b0 + 1, k]; run = np.maximum.accumulate(v); j = np.maximum.accumulate(np.where(v >= run, np.arange(len(v)), 0)); best[a0:b0 + 1] = run + cs[a0:b0 + 1, k]; back.append((a0, a0 + j))
            elif b0 >= a0 + m:                           # letter: its length has a usual value
                e = np.arange(a0 + m, b0 + 1)[:, None]; d = np.arange(m, MAX_LEN + 1)[None]; s = e - d; ok = s >= a0; s = np.where(ok, s, a0)
                v = np.where(ok, prev[s] + cs[e, k] - cs[s, k] + usual[CLASS[ph[k]]][d - 1], low); j = v.argmax(1); q = np.arange(len(j)); best[a0 + m:b0 + 1] = v[q, j]; back.append((a0 + m, s[q, j]))
            else: raise ValueError(f"word {words[seq[k][1]][2]!r} has no room for its letters; check its times")
            prev = best
        t = T if prev[T] > low / 10 else int(prev.argmax()); seg = [None] * n
        if prev[t] <= low / 10: raise ValueError("the word times do not fit the recording")
        for k in range(n - 1, -1, -1): f, arg = back[k]; s = int(arg[t - f]); seg[k] = (s, t); t = s
        if r == rounds - 1: break
        own, cls = {}, {}
        for p, (s, e) in zip(ph, seg):
            if e > s: own.setdefault(p, []).append(np.arange(s, e)); cls.setdefault(CLASS[p], []).append(np.arange(s, e))
        cols = []
        for p in kinds:
            c = np.concatenate(cls.get(CLASS[p], [np.arange(T)])); i = np.concatenate(own.get(p, [c])); w = len(i) / (len(i) + 25)
            mu, var = w * A[i].mean(0) + (1 - w) * A[c].mean(0), np.maximum(w * A[i].var(0) + (1 - w) * A[c].var(0), .12); cols.append(-.5 * ((A - mu) ** 2 / var + np.log(var)).sum(1))
        em = (.35 * (np.stack(cols, 1) + first))[:, col]
    return [(p, w, s / FPS, e / FPS) for (p, w), (s, e) in zip(seq, seg)]


def table(seg, words, x, sr, skip=()):
    """letters with pitch, level and a flag for places that must not be borrowed from"""
    import numpy as np
    from splice import pitch
    f, hop = pitch(x, sr); rows = []
    for p, w, s, e in seg:
        if p == "_":
            if e - s > .03: rows.append({"p": "_", "s": s, "e": e})
            continue
        k = f[int(s / hop):max(int(s / hop) + 1, int(e / hop))]; k = k[k > 0]; z = x[int(s * sr):int(e * sr)]
        rows.append({"p": p, "s": round(s, 3), "e": round(e, 3), "w": words[w][2], "hz": round(float(np.median(k)), 1) if len(k) else 0, "db": round(float(20 * np.log10(np.sqrt((z ** 2).mean()) + 1e-9)), 1),
                     "bad": bool(any(min(e, b) - max(s, a) > min(.015, .3 * (e - s)) for a, b in skip) or (len(words[w]) > 3 and words[w][3] < .5))})
    return rows


def differ(a, b): return 0 if a == b else .35 if CLASS.get(a, "_") == CLASS.get(b, "_") else .9


def find(rows, text, left="_", right="_", hz=None, near=None, top=3, say=None):
    """cheapest chains of source pieces for the wanted letters. Cost = pieces + wrong neighbours + pitch distance + steps at the joins"""
    import math
    want = spell(text, say); n = len(want); side = [left] + want + [right]; got = [[] for _ in range(n + 1)]
    if not n: raise ValueError("nothing to say")
    med = lambda v: sorted(v)[len(v) // 2] if v else 0
    for i in range(n):
        for k in range(len(rows)):
            j = 0
            while i + j < n and k + j < len(rows) and rows[k + j]["p"] == want[i + j] and not rows[k + j]["bad"]:
                j += 1; seg = rows[k:k + j]; a = rows[k - 1]["p"] if k else "_"; b = rows[k + j]["p"] if k + j < len(rows) else "_"; soft = lambda c: .6 if CLASS[c] in "PS" else 1
                cost = 1 + differ(a, side[i]) * soft(want[i]) + differ(b, side[i + j + 1]) * soft(want[i + j - 1]); hs = [q["hz"] for q in seg if q["hz"]]
                if hz and hs: cost += min(2, abs(12 * math.log2(med(hs) / hz)) / 4)
                cost += sum(max(0, .055 - (q["e"] - q["s"])) * 20 for q in seg if CLASS[q["p"]] == "V")      # a swallowed vowel is a poor donor
                for m, q in enumerate(seg):                                                                   # d after n is a different, very short d
                    if CLASS[q["p"]] == "B":
                        l0, l1 = (rows[k + m - 1]["p"] if k + m else "_"), side[i + m]; cost += 1.3 * ((CLASS.get(l0) == "N") != (CLASS.get(l1) == "N")) + (.5 if q["e"] - q["s"] < .03 and CLASS.get(l1) == "V" else 0)
                if near is not None: cost += min(.4, abs(seg[0]["s"] - near) / 60)                             # same scene, same room
                got[i].append((cost, j, k))
    best = [[(0, [])]] + [[] for _ in range(n)]; missing = sorted({want[i] for i in range(n) if not got[i]})
    if missing: return {"letters": "".join(want), "missing": missing, "options": []}
    for i in range(n):
        for c0, path in best[i]:
            for c, j, k in sorted(got[i])[:60]:
                cost = c0 + c
                if path:
                    pj, pk = path[-1]; q, r = rows[pk + pj - 1], rows[k]
                    if pk < k + j and k < pk + pj: cost += 2                                                    # the same sound twice in a row is heard as a stutter
                    if pk + pj == k: cost -= 1                                                                 # neighbours in the source: no join
                    else: cost += abs(q["db"] - r["db"]) / 12 + (abs(12 * math.log2(q["hz"] / r["hz"])) / 5 if q["hz"] and r["hz"] else 0) + (.5 if CLASS[q["p"]] == CLASS[r["p"]] == "V" else 0)
                best[i + j].append((cost, path + [(j, k)]))
        for m in range(i + 1, n + 1): best[m] = sorted(best[m], key=lambda v: v[0])[:40]
    out, seen = [], set()
    for c, path in best[n]:
        runs = []
        for j, k in path:                                                                                     # neighbours become one piece
            if runs and runs[-1][1] == k: runs[-1][1] = k + j
            else: runs.append([k, k + j])
        key = tuple(map(tuple, runs))
        if key in seen: continue
        seen.add(key); out.append({"cost": round(c, 2), "pieces": [{"letters": "".join(q["p"] for q in rows[a:b]), "a": rows[a]["s"], "b": rows[b - 1]["e"], "hz": med([q["hz"] for q in rows[a:b] if q["hz"]]), "db": rows[a]["db"], "from": rows[a]["w"]} for a, b in runs]})
        if len(out) == top: break
    return {"letters": "".join(want), "missing": [], "options": out}


def odd(rows):
    """letters far longer or shorter than this speaker's usual ones: often the place where a sound was dragged, doubled or swallowed"""
    r = [(q["e"] - q["s"]) * 1000 / TYPICAL_MS[CLASS[q["p"]]] if q["p"] != "_" else 0 for q in rows]; v = sorted(k for k in r if k); mid = v[len(v) // 2] if v else 1
    return [{"letter": q["p"], "word": q["w"], "at": q["s"], "to": q["e"], "times_usual": round(k / mid, 1)} for i, (q, k) in enumerate(zip(rows, r)) if k and (k / mid > 2.3 or k / mid < .3) and not any(z["p"] == "_" for z in rows[i + 1:i + 3])]


def spans(text): return [tuple(float(v) for v in p.split("-")) for p in text.split(",") if p.strip()] if text else []


def selftest():
    assert spell("Yemyeşil") == list("yemyeşil") and spell("DOĞRU") == list("doru") and spell("Hyde", {"hyde": "hayd"}) == list("hayd") and spell("IŞIK") == list("ışık")
    rows = [{"p": c, "s": i * .08, "e": i * .08 + .08, "w": "x", "hz": 200 if CLASS[c] in "VNLB" else 0, "db": -20, "bad": False} for i, c in enumerate("bugünlonca")]
    r = find(rows, "ünlo")["options"]; assert r[0]["pieces"][0]["letters"] == "ünlo" and len(r[0]["pieces"]) == 1
    r = find(rows, "canlo")["options"][0]["pieces"]; assert [p["letters"] for p in r][0] == "ca" and "".join(p["letters"] for p in r) == "canlo"
    assert find(rows, "ş")["missing"] == ["ş"]
    return {"status": "ok"}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--json", action="store_true"); sub = ap.add_subparsers(dest="cmd")
    a = sub.add_parser("align"); a.add_argument("audio"); a.add_argument("words"); a.add_argument("--out", required=True); a.add_argument("--say", default="{}"); a.add_argument("--skip", default="", help="spans said wrong, for example 37.6-41.3,10.5-10.7")
    f = sub.add_parser("find"); f.add_argument("letters"); f.add_argument("text"); f.add_argument("--left", default="_"); f.add_argument("--right", default="_"); f.add_argument("--hz", type=float); f.add_argument("--near", type=float); f.add_argument("--top", type=int, default=3); f.add_argument("--say", default="{}")
    for p in (a, f): p.add_argument("--json", action="store_true")
    o = ap.parse_args(argv)
    try:
        if o.selftest: r = selftest()
        elif o.cmd == "align":
            import soxr
            from splice import read
            x, sr = read(o.audio); words = json.loads(Path(o.words).read_text(encoding="utf-8")); words = words["words"] if isinstance(words, dict) else words
            m = x.mean(1); seg = align(soxr.resample(m, sr, SR).astype("float32"), words, json.loads(o.say)); rows = table(seg, words, m, sr, spans(o.skip))
            Path(o.out).write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8"); r = {"status": "ok", "letters": sum(q["p"] != "_" for q in rows), "blocked": sum(q.get("bad", False) for q in rows), "odd": odd(rows), "out": o.out}
        elif o.cmd == "find": r = {"status": "ok", **find(json.loads(Path(o.letters).read_text(encoding="utf-8")), o.text, o.left, o.right, o.hz, o.near, o.top, json.loads(o.say))}; r["status"] = "ok" if r["options"] else "missing"
        else: ap.print_help(); return 2
    except (OSError, ValueError, KeyError) as e: r = {"status": "error", "error": str(e)}
    print(json.dumps(r, ensure_ascii=False)); return 0 if r["status"] == "ok" else 1


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.exit(main())
