#!/usr/bin/env python3
"""Ears for an agent that cannot hear: measure a finished piece, score it out of 100, draw it, find its beat.

The numbers catch what goes wrong in code-made music (muddy, thin on a phone, buried melody, flat, no ending,
hit off the picture). They do not prove beauty: the listener still chooses between the options that pass.

Usage:
  listen.py music.wav --score score.json [--stems DIR] [--picture out.png] [--json]
  listen.py --beats track.mp3 [--json]        bpm, first beat and bar length of any music or video file
  listen.py --grid --bpm 90 --seconds 20      beat times from a tempo
  listen.py --selftest [--json]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
PASS = 80
PHONE = (250, 9000)                       # what a phone speaker plays, roughly
ACOUSTIC = ("warm", "film", "cinematic", "ambient", "jazz", "playful", "advert")


def sibling(name):
    spec = importlib.util.spec_from_file_location(f"music_gen_{name}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def decode(path, sr, ch=1):
    import numpy as np
    exe = shutil.which("ffmpeg")
    if not exe:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
    r = subprocess.run([exe, "-nostdin", "-v", "error", "-i", str(path), "-ac", str(ch), "-ar", str(sr), "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        raise ValueError(f"cannot read {Path(path).name}: {r.stderr.decode(errors='replace').strip()[-160:]}")
    x = np.frombuffer(r.stdout, np.float32)
    return x if ch == 1 else x.reshape(-1, ch).T.astype(float)


# ---------- the score on paper ----------
def paper(score):
    """Measures on the notes: key fit, variety, motif, groove, holes."""
    mel = score["melody"]; key = score["key"]; nb = score["beats"]
    scale = {(key + d) % 12 for d in ((0, 2, 4, 5, 7, 9, 11) if score["mode"] == "major" else (0, 2, 3, 5, 7, 8, 10, 11))}
    notes = [n for p in score["parts"].values() if p["role"] not in ("drums", "swell") and p["inst"] not in ("triangle", "chimes") for n in p["notes"]]
    w = {}
    for n in notes:
        w[n[2] % 12] = w.get(n[2] % 12, 0) + n[1]
    tot = sum(w.values()) or 1; ent = -sum(v / tot * math.log2(v / tot) for v in w.values())
    inside = sum(v for k, v in w.items() if k in scale) / tot
    bars = {}
    for n in mel[:-1]:
        bars.setdefault(int(n[0] // 4), []).append((round(n[0] % 4, 2), n[1]))
    rhythms = [tuple(sorted(o for o, _ in b)) for _, b in sorted(bars.items())]
    same = [len(set(a) & set(b)) / max(1, len(set(a) | set(b))) for i, a in enumerate(rhythms) for b in rhythms[i + 1:i + 3]]
    iv = [abs(b[2] - a[2]) for a, b in zip(mel, mel[1:])]
    onsets = sorted({round(n[0] * 2) / 2 for p in score["parts"].values() if p["role"] != "swell" for n in p["notes"] if n[0] < nb})
    hole = max((b - a for a, b in zip([0] + onsets, onsets + [nb])), default=nb)
    return {"in_key": round(inside, 3), "pitch_entropy": round(ent, 2), "motif": round(sum(same) / len(same), 2) if same else 1.0,
            "steps": round(sum(1 for i in iv if i <= 4) / max(1, len(iv)), 2), "range": max(n[2] for n in mel) - min(n[2] for n in mel),
            "longest_hole_beats": hole, "melody_cost": score.get("melody_cost", 0)}


# ---------- the sound ----------
def onset_near(R, x, t, span=.12):
    """Seconds between the expected hit and the strongest attack around it."""
    np = R.np; sr = R.SR; m = R.hp(x.mean(0), 150, 2); a, b = int(max(0, t - span) * sr), int(min(x.shape[1] / sr, t + span + .05) * sr)
    h = 96; seg = m[max(0, a - h * 8):b]; n = len(seg) // h
    if n < 12:
        return None
    e = np.log10((seg[:n * h].reshape(n, h) ** 2).mean(1) + 1e-9); rise = np.maximum(0, e[6:] - np.array([e[i:i + 5].mean() for i in range(len(e) - 6)]))
    if rise.max() <= 0:
        return None
    at = (max(0, a - h * 8) + (np.arange(len(rise)) + 6) * h) / sr - t; near = np.abs(at) <= .06
    if near.any() and rise[near].max() >= .45 * rise.max():        # a clear attack close to the hit wins over the note before it
        return round(float(at[int(np.argmax(np.where(near, rise, 0)))]), 4)
    return round(float(at[int(np.argmax(rise >= .6 * rise.max()))]), 4)


def click(np, x, sr=48000):
    """A digital click is a jump in one or two samples; a bright attack is many. Ratio of the largest jump to the 24th largest within 5 ms."""
    d = np.abs(np.diff(x[:, :-10], 3)).max(0); worst = 0.0
    left = d.copy()
    for _ in range(12):
        i = int(left.argmax()); w = np.sort(d[max(0, i - 240):i + 240]); left[max(0, i - 240):i + 240] = 0
        if d[i] > .03 and len(w) > 48:
            worst = max(worst, float(d[i] / (w[-24] + 1e-6)))
    return round(worst, 1)


def measure(x, score=None, stems=None):
    R = sibling("render"); np = R.np; sr = R.SR; L = R.lufs(x); M, S = (x[0] + x[1]) / 2, (x[0] - x[1]) / 2; secs = x.shape[1] / sr
    phone = R.lufs(R.lp(R.hp(x, PHONE[0], 2), PHONE[1])) - L
    b = int(.1 * sr); env = 10 * np.log10(np.array([(M[i:i + b] ** 2).mean() for i in range(0, len(M) - b, b)]) + 1e-12); loud = np.percentile(env, 90)
    body = env[:int((score["hit"] if score else secs * .8) * 10)]; quiet = run = 0
    for e in body:
        run = run + 1 if e < loud - 32 else 0; quiet = max(quiet, run)
    out = {"lufs": round(L, 2), "true_peak": round(R.true_peak(x), 2), "bands": [round(v, 1) for v in R.band_shares(x)], "phone_loss": round(phone, 1),
           "mono_loss": round(R.lufs(np.vstack([M, M])) - L, 1), "width": round(float((S ** 2).mean() / ((M ** 2).mean() + 1e-12)), 3),
           "crest": round(float(20 * np.log10(np.abs(x).max() / np.sqrt((x ** 2).mean()))), 1), "gap_s": round(quiet * .1, 1),
           "end_db": round(float(20 * np.log10(np.abs(x[:, -int(.03 * sr):]).max() + 1e-9)), 1), "click": click(np, x)}
    if score:
        out["hit_offset_ms"] = None if (o := onset_near(R, x, score["hit"])) is None else round(o * 1000, 1)
        spb = 60 / score["bpm"]; lv = {}
        for s in score["sections"]:
            a, c = (int((score["start"] + s[k] * spb) * sr) for k in ("from", "to")); lv[s["name"]] = round(R.lufs(x[:, a:c]), 1) if c - a > .5 * sr else None
        out["sections"] = lv
    if stems and score:
        lead = [v for k, v in stems.items() if score["parts"][k]["role"] == "lead"]; back = [v for k, v in stems.items() if score["parts"][k]["role"] in ("comp", "pad", "bass", "drums")]
        if lead and back:
            out["lead_over_backing"] = round(R.lufs(sum(lead)) - R.lufs(sum(back)), 1)
    return out


def judge(score, m, p):
    """Points and problems. Limits come from the research notes and from 13 licensed tracks measured in 2026-12."""
    R = sibling("render"); pts, bad = {}, []

    def give(name, points, ok, why):
        pts[name] = points if ok else 0
        if not ok:
            bad.append(why)
    st = score["style"]; want = R.TILT.get(st, R.TILT["default"]); off = max(abs(a - b) for a, b in zip(m["bands"][:3], want[:3]))
    give("melody_rules", 10, p["melody_cost"] <= 4.5 and p["steps"] >= .6, f"melody is jumpy or shapeless (cost {p['melody_cost']}, steps {p['steps']})")
    give("motif", 8, p["motif"] >= .3, f"bars share too little rhythm ({p['motif']}): no motif to remember")
    give("key", 7, p["in_key"] >= .88 and (1.8 if score["beats"] <= 16 else 2.2) <= p["pitch_entropy"] <= 3.4, f"notes outside the key or too few pitches ({p['in_key']}, {p['pitch_entropy']})")
    give("no_holes", 5, p["longest_hole_beats"] <= 4 and m["gap_s"] <= .6, f"silent hole ({p['longest_hole_beats']} beats, {m['gap_s']} s)")
    give("balance", 12, off <= 4.5, f"band balance {off:.1f} dB away from the style target {want}, measured {m['bands']}")
    give("phone", 8, m["phone_loss"] >= -6, f"loses {-m['phone_loss']} LU on a phone speaker")
    lead = m.get("lead_over_backing"); give("melody_level", 10, lead is None or -4.5 <= lead <= 6, f"melody sits {lead} LU against the backing (want -4.5 to 6)")
    give("space", 6, .02 <= m["width"] <= 2.2 and m["mono_loss"] >= -5, f"width {m['width']}, mono loss {m['mono_loss']}")
    v = [x for x in m.get("sections", {}).values() if x is not None]
    give("shape", 9, len(v) < 3 or max(v) - min(v) >= 2.0, f"sections are equally loud {m.get('sections')}")
    give("dynamics", 5, 8 <= m["crest"] <= 24, f"crest factor {m['crest']} dB")
    h = m.get("hit_offset_ms"); give("hit", 12, h is not None and abs(h) <= 34, f"final chord {h} ms from the hit")
    give("ending", 4, m["end_db"] <= -40, f"cut off at the end ({m['end_db']} dBFS)")
    give("clean", 4, m["true_peak"] <= -1.0 and m["click"] < 25, f"peak {m['true_peak']} dBTP, click ratio {m['click']}")
    total = sum(pts.values())
    return {"points": total, "verdict": "PASS" if total >= PASS and pts["hit"] and pts["clean"] else "FAIL", "problems": bad, "detail": pts}


def picture(x, score, path):
    """Waveform and spectrogram with section, chord and hit marks."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    R = sibling("render"); np = R.np; sr = R.SR; m = x.mean(0); f, t, s = R.sig.spectrogram(m, sr, nperseg=4096, noverlap=3072)
    fig, ax = plt.subplots(2, 1, figsize=(12, 6), sharex=True, gridspec_kw={"height_ratios": [1, 2.4]})
    ax[0].plot(np.arange(0, len(m), 32) / sr, m[::32], lw=.4, color="#1f2937"); ax[1].pcolormesh(t, f, 10 * np.log10(s + 1e-12), vmin=-105, vmax=-45, cmap="magma", shading="auto")
    ax[1].set_yscale("log"); ax[1].set_ylim(40, 14000); ax[1].set_xlabel("s"); spb = 60 / score["bpm"]
    for c in score["chords"]:
        ax[1].text(score["start"] + c["t"] * spb, 11000, c["sym"], color="w", fontsize=7, va="top")
    for k in score["sections"]:
        q = score["start"] + k["from"] * spb; ax[0].axvline(q, color="#2563eb", lw=.8); ax[0].text(q, .95 * abs(m).max(), k["name"], fontsize=8, color="#2563eb")
    for a in ax:
        a.axvline(score["hit"], color="#dc2626", lw=1)
    fig.suptitle(f"{score['style']} · {score['bpm']:.0f} bpm · {score['lead']}"); fig.tight_layout(); fig.savefig(path, dpi=80); plt.close(fig)


# ---------- beat of any file ----------
def grid(bpm, seconds):
    if not (0 < bpm <= 500 and 0 < seconds <= 3600):
        raise ValueError("invalid tempo or length")
    return [round(i * 60 / bpm, 5) for i in range(math.ceil(seconds * bpm / 60))]


def beats(path, low=70, high=180):
    """Tempo and first beat from onset strength. Autocorrelation gives the rough tempo (method after
    rehan-remade/universal-modder, MIT); a comb over the whole track then refines it, because one frame of
    error in the period drifts by whole beats in a minute."""
    import numpy as np
    sr, hop, win = 22050, 256, 1024
    x = decode(path, sr)
    if len(x) < 4 * sr:
        raise ValueError("needs at least 4 seconds of audio")
    if np.abs(x).max() < 1e-3:
        raise ValueError("audio is silent")
    x = x[:180 * sr]
    mag = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, win)[::hop] * np.hanning(win), axis=1))
    rise = np.maximum(np.diff(np.log1p(30 * mag), axis=0), 0)
    norm = lambda v: (v - v.mean()) / (v.std() + 1e-9)
    flux = norm(norm(rise.sum(1)) + norm(rise[:, :4].sum(1)))  # the kick (under about 80 Hz) decides which half is the beat
    fps, n = sr / hop, len(flux)
    m = 1 << (2 * n).bit_length()
    ac = np.fft.irfft(np.abs(np.fft.rfft(flux, m)) ** 2)[:n]
    lags = np.arange(max(1, int(60 * fps / high)), min(n - 1, int(60 * fps / low) + 1))
    pref = lambda bpm: np.exp(-.5 * (np.log2(bpm / 115) / .9) ** 2)  # mild preference for walking tempo
    rough = 60 * fps / lags[np.argmax(ac[lags] * pref(60 * fps / lags))]

    def comb(bpm):
        period = 60 * fps / bpm
        k = np.arange(int((n - 1) / period))[:, None] * period
        phase = np.arange(0, period, .5)[None, :]
        return np.interp(np.minimum(k + phase, n - 1), np.arange(n), flux).mean(0)

    # the rough tempo may be a half, a double or two thirds of the real one: refine each and keep the best supported
    found = [max(np.arange(c * .96, c * 1.04, .1), key=lambda b: comb(b).max()) for c in (rough * k for k in (.5, 2 / 3, 1, 1.5, 2)) if low <= c <= high]
    bpm = max(found, key=lambda b: comb(b).max() * pref(b))
    bpm = max(np.arange(bpm - .1, bpm + .1, .01), key=lambda b: comb(b).max())
    score = comb(bpm)
    first = (int(np.argmax(score)) * .5 + 1 + win / 2 / hop) / fps + .009  # window centre; a window sees an onset 9 ms early (checked on 6 known scores)
    first %= 60 / bpm
    return {"bpm": round(float(bpm), 2), "first_beat": round(float(first), 3), "bar_s": round(240 / float(bpm), 3),
            "seconds": round(len(x) / sr, 2), "strength": round(float(score.max()), 2)}


def selftest():
    fails, skipped = [], []
    if grid(120, 2) != [0, .5, 1, 1.5]:
        fails.append("grid")
    s = sibling("compose").make({"style": "advert", "seconds": 8, "tries": 12}); p = paper(s)
    if not .85 <= p["in_key"] <= 1 or p["range"] > 24:
        fails.append(f"paper {p}")
    try:
        import numpy as np, scipy, pedalboard  # noqa: F401,E401
        q = np.zeros((2, 48000)); q[:, 24000:] = .4
        if click(np, q) < 25 or click(np, np.random.default_rng(1).normal(0, .1, (2, 48000))) > 25:
            fails.append("click detector")
    except ImportError as e:
        skipped.append(f"sound checks ({e.name} not installed)")
    else:
        t = np.arange(8 * 48000) / 48000; env = np.exp(-((t - s["hit"]) % 8) / .8) * (t >= s["hit"]) + .1 * np.exp(-t / 2)
        x = np.vstack([sum(np.sin(2 * np.pi * f * t) for f in (220, 330, 554))] * 2) * env * .2
        m = measure(x, s)
        if m["hit_offset_ms"] is None or abs(m["hit_offset_ms"]) > 12:
            fails.append(f"hit offset {m['hit_offset_ms']}")
        if judge(s, m | {"true_peak": 1.0}, p)["verdict"] != "FAIL":
            fails.append("clipped audio passes")
    return {"status": "ok" if not fails else "fail", "selftest": "listen.py", "failures": fails, "skipped": skipped}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio", nargs="?"); ap.add_argument("--score"); ap.add_argument("--stems"); ap.add_argument("--picture"); ap.add_argument("--beats")
    ap.add_argument("--grid", action="store_true"); ap.add_argument("--bpm", type=float); ap.add_argument("--seconds", type=float)
    ap.add_argument("--json", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.selftest:
            res = selftest()
        elif a.beats:
            f = beats(a.beats); res = {"status": "ok", **f, "warnings": [] if f["strength"] >= 1 else ["weak pulse: confirm the tempo by ear before cutting on it"]}
        elif a.grid:
            res = {"status": "ok", "beats": grid(a.bpm or 0, a.seconds or 0)}
        elif a.audio:
            x = decode(a.audio, 48000, 2); s = json.loads(Path(a.score).read_text(encoding="utf-8")) if a.score else None
            st = {p.stem: decode(p, 48000, 2) for p in Path(a.stems).glob("*.wav")} if a.stems else None
            m = measure(x, s, st); res = {"status": "ok", "measured": m}
            if s:
                p = paper(s); res |= {"paper": p, **judge(s, m, p)}
                if a.picture:
                    picture(x, s, a.picture); res["picture"] = a.picture
        else:
            ap.error("give an audio file, --beats FILE or --grid")
    except (ValueError, OSError, ImportError) as e:
        res = {"status": "fail", "error": str(e)}
    print(json.dumps(res, ensure_ascii=False) if a.json else json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
