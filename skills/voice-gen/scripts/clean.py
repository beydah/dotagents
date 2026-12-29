#!/usr/bin/env python3
"""Measures a voice recording and cleans only what the numbers show. A clean recording comes back untouched.

  clean.py measure in.mp4 --json                                   noise, hum, clipping, scene levels, loudness, what to do
  clean.py run in.mp4 --out clean.wav [--mode natural|studio] [--cuts 6.6,13.2] [--lufs -14] [--mux out.mp4]

natural (default): the background gets at most 4 dB softer, the place stays audible. studio: at most 12 dB.
Every step is bounded: whatever the cleaner removes, a fixed share of the original stays in, and the consonants (4-9 kHz) are compared
before and after; if they lose more than 1.5 dB the step is made weaker. Transcribe again afterwards (check.py words)."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from splice import SR, ffmpeg, meters, mux, pitch, read, write  # noqa: E402

KIT = Path(os.environ.get("VOICE_GEN_HOME", Path.home() / ".cache" / "voice-gen"))
DENOISER = KIT / "models" / "dpdfnet2_48khz_hr.onnx"
MODES = {"natural": 4.0, "studio": 12.0}                 # dB the background may fall
QUIET_ENOUGH = 38                                        # speech this far over the noise needs no noise step
HUM_DB, SCENE_STEP, SCENE_MAX = 6.0, 1.0, 4.0
CONSONANT_LOSS = 1.5


def frames(m, size=.02):
    import numpy as np
    n = int(size * SR); k = len(m) // n; return 10 * np.log10((m[:k * n].reshape(k, n) ** 2).mean(1) + 1e-12)


def speech_level(m):
    """level of the talking parts and of the quietest tenth, in dB"""
    import numpy as np
    f = frames(m); top = np.percentile(f, 95); talk = f[f > top - 18]; return float(10 * np.log10((10 ** (talk / 10)).mean())), float(np.percentile(f, 8))


def scene_cuts(path, threshold=.25):
    r = subprocess.run([ffmpeg(), "-nostdin", "-hide_banner", "-i", str(path), "-an", "-vf", f"scale=320:-2,select='gt(scene,{threshold})',showinfo", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    return [round(float(t), 3) for t in re.findall(r"pts_time:([\d.]+)", r)]


def hum(m, talk=None):
    """mains hum in the quiet frames: how far 50 or 60 Hz and their multiples stand over their surroundings. Only tones that can be
    heard count (at most 60 dB under the speech), and `tones` names the ones that are really there"""
    import numpy as np
    n = SR; f = frames(m, .1); q = np.argsort(f)[:max(5, len(f) // 6)]; w = np.hanning(int(.1 * SR)); s = np.zeros(n // 2 + 1); talk = speech_level(m)[0] if talk is None else talk
    for i in q: s += np.abs(np.fft.rfft(m[i * len(w):(i + 1) * len(w)] * w, n)) ** 2 / len(q)
    best = {"hz": 0, "db": 0.0, "tones": []}
    for base in (50, 60):
        d = []
        for k in (1, 2, 3, 4):
            c = base * k; side = np.r_[s[c - 25:c - 12], s[c + 12:c + 25]]; top = s[c - 2:c + 3].max(); heard = 10 * np.log10(8 * top / len(w) ** 2 + 1e-15) > talk - 60; d.append(10 * np.log10(top / (np.median(side) + 1e-15) + 1e-9) if heard else 0.0)
        v = float(np.sort(d[:3])[-2])                   # two of the first three must agree
        if v > best["db"]: best = {"hz": base, "db": round(v, 1), "tones": [base * (k + 1) for k, e in enumerate(d) if e > HUM_DB]}
    return best


def measure(x, cuts=()):
    import numpy as np
    R = meters(); m = x.mean(1); talk, noise = speech_level(m); peak = float(np.abs(x).max()); flat = int(((np.abs(m[1:-1]) > .985 * peak) & (np.abs(m[1:-1] - m[:-2]) < 1e-5) & (peak > .97)).sum()); edges = [0, *cuts, len(m) / SR]; scenes = []
    for a, b in zip(edges, edges[1:]):
        z = m[int(a * SR):int(b * SR)]
        if len(z) > .5 * SR:
            s, q = speech_level(z); scenes.append({"from": round(a, 2), "to": round(b, 2), "speech_db": round(s, 1), "noise_db": round(q, 1), "talks": bool(s - q > 9 and s > talk - 14)})
    h = hum(m, talk); lv = [s["speech_db"] for s in scenes if s["talks"]]; todo = []
    if h["db"] > HUM_DB: todo.append(f"hum at {h['hz']} Hz, {h['db']} dB over its surroundings: notch")
    if talk - noise < QUIET_ENOUGH: todo.append(f"background {talk - noise:.0f} dB under the speech: soften it")
    if lv and max(lv) - min(lv) > 2 * SCENE_STEP: todo.append(f"scene levels differ by {max(lv) - min(lv):.1f} dB: level them")
    if flat: todo.append(f"{flat} clipped samples: ask for the original recording")
    return {"seconds": round(len(m) / SR, 2), "speech_db": round(talk, 1), "noise_db": round(noise, 1), "speech_over_noise": round(talk - noise, 1), "hum": h, "clipped": flat, "lufs": round(R.lufs(x.T), 1), "true_peak": round(R.true_peak(x.T), 1), "scenes": scenes, "todo": todo}


def notch(x, tones):
    """only the tones that were found: 200 Hz may be the hum's fourth harmonic, but it may also be the speaker"""
    from scipy.signal import iirnotch, sosfiltfilt, tf2sos
    for hz in tones: x = sosfiltfilt(tf2sos(*iirnotch(hz, hz / 4, SR)), x, axis=0)
    return x


def denoised(m):
    """a cleaner version of the voice: the small network when installed, else a filter built from the recording's own quiet frames"""
    import numpy as np
    if DENOISER.is_file():
        try:
            sys.path.insert(0, str(KIT / "py")); import sherpa_onnx as so
            d = so.OfflineSpeechDenoiser(so.OfflineSpeechDenoiserConfig(model=so.OfflineSpeechDenoiserModelConfig(dpdfnet=so.OfflineSpeechDenoiserDpdfNetModelConfig(model=DENOISER.as_posix()), num_threads=4)))
            r = d(m.astype("float32"), SR); y = np.asarray(r.samples, float); y = np.pad(y, (0, max(0, len(m) - len(y))))[:len(m)]
            if r.sample_rate == SR: return y, "dpdfnet"
        except ImportError: pass
    from scipy.ndimage import gaussian_filter
    from scipy.signal import istft, stft
    _, _, F = stft(m, SR, nperseg=2048, noverlap=1536); P = np.abs(F) ** 2; e = P.sum(0); n = np.median(P[:, e <= np.percentile(e, 12)], 1)[:, None] * 1.4; snr = np.maximum(P / (n + 1e-15) - 1, 0)
    return istft(F * gaussian_filter(snr / (snr + 1), (1.5, 1.5)), SR, nperseg=2048, noverlap=1536)[1][:len(m)], "filter"


def hiss(m):
    """level of the 4-9 kHz band per frame: the s, t and sh sounds"""
    from scipy.signal import butter, sosfilt
    return frames(sosfilt(butter(4, [4000, 9000], "bp", fs=SR, output="sos"), m))


def soften(x, limit):
    """x (n, 2) with the background at most `limit` dB softer. A share of the original always stays"""
    import numpy as np
    m = x.mean(1); y, tool = denoised(m); f = frames(m); talk = f > np.percentile(f, 95) - 18; h = hiss(m); k = talk & (h > max(np.percentile(h[talk], 80), np.percentile(h, 10) + 8)); mean = lambda v: float(10 * np.log10((10 ** (v[k] / 10)).mean() + 1e-12)); keep = 10 ** (-limit / 20)
    for _ in range(6):
        z = m * keep + y * (1 - keep); lost = mean(h) - mean(hiss(z)) if k.any() else 0.0
        if lost <= CONSONANT_LOSS: break
        keep = keep + (1 - keep) * .35                   # the s and t sounds lost too much: weaker
    d = x - m[:, None]; return z[:, None] + d * keep, {"tool": tool, "at_most_db": round(-20 * float(np.log10(keep)), 1), "consonants_db": round(-lost, 1)}


def level(x, cuts):
    """scenes with speech move toward the middle one, at most 4 dB, with 20 ms ramps at the cuts"""
    import numpy as np
    info = measure(x, cuts)["scenes"]; lv = [s["speech_db"] for s in info if s["talks"]]; g = np.zeros(len(x)); out = []
    if len(lv) < 2: return x, []
    t = float(np.median(lv))
    for s in info:
        d = float(np.clip(t - s["speech_db"], -SCENE_MAX, SCENE_MAX)) if s["talks"] else 0.0
        if abs(d) >= SCENE_STEP: g[int(s["from"] * SR):int(s["to"] * SR)] = d
        out.append(round(d if abs(d) >= SCENE_STEP else 0, 1))
    n = int(.02 * SR); return x * (10 ** (np.convolve(np.pad(g, n, "edge"), np.ones(n) / n, "same")[n:n + len(g)] / 20))[:, None], out


def loud(x, target=-14.0, ceiling=-1.5):
    """fixed gain, then a limiter that looks ahead; repeated until the loudness fits"""
    import numpy as np
    from scipy.ndimage import minimum_filter1d
    from scipy.signal import resample_poly
    R = meters(); y = x; gain = target - R.lufs(x.T); top = 10 ** (ceiling / 20)
    for _ in range(5):
        y = x * 10 ** (gain / 20); p = np.abs(resample_poly(y, 4, 1, axis=0)).max(1)[:len(y) * 4].reshape(-1, 4).max(1); n = int(.003 * SR); w = np.hanning(2 * n + 1); g = np.minimum(1, top / np.maximum(p, 1e-9))
        if g.min() < 1: y = y * np.convolve(np.pad(minimum_filter1d(g, 2 * n + 1), n, "edge"), w / w.sum(), "valid")[:, None]
        miss = target - R.lufs(y.T)
        if abs(miss) < .1: break
        gain += miss
    return y, {"lufs": round(R.lufs(y.T), 2), "true_peak": round(R.true_peak(y.T), 2), "gain_db": round(gain, 1)}


def clean(x, cuts=(), mode="natural", lufs=None):
    import numpy as np
    from scipy.signal import butter, sosfiltfilt
    before = measure(x, cuts); steps = []; f, _ = pitch(x.mean(1)[:20 * SR], SR); low = float(np.percentile(f[f > 0], 5)) if (f > 0).any() else 120; z = x.copy()
    if before["hum"]["db"] > HUM_DB: z = notch(z, before["hum"]["tones"]); steps.append({"step": "hum", **before["hum"]})
    cut = min(80, .6 * low); rumble = sosfiltfilt(butter(2, cut, "low", fs=SR, output="sos"), z, axis=0); r = float(10 * np.log10((rumble ** 2).mean() / ((z ** 2).mean() + 1e-15) + 1e-12))
    if r > -25: z = z - rumble; steps.append({"step": "rumble", "below_hz": round(cut)})
    if before["speech_over_noise"] < QUIET_ENOUGH: z, i = soften(z, MODES[mode]); steps.append({"step": "background", **i})
    z, g = level(z, cuts)
    if any(g): steps.append({"step": "scene levels", "gain_db": g})
    if lufs is not None: z, i = loud(z, lufs); steps.append({"step": "loudness", **i})
    return z, {"mode": mode, "steps": steps, "before": before, "after": measure(z, cuts), "note": "" if steps else "already clean: nothing was changed"}


def selftest():
    fails, skipped = [], []
    try:
        import numpy as np
        t = np.arange(6 * SR) / SR; v = sum(np.sin(2 * np.pi * 200 * k * t) / k for k in range(1, 12)) * (np.sin(2 * np.pi * .9 * t) > 0) * .08; x = np.stack([v, v], 1) + np.random.default_rng(1).normal(0, 1e-5, (len(t), 2))
        c, r = clean(x)
        if r["steps"] or (c != x).any(): fails.append(f"clean sound was changed: {r['steps']}")
        h = x + (.01 * np.sin(2 * np.pi * 50 * t) + .008 * np.sin(2 * np.pi * 100 * t) + .006 * np.sin(2 * np.pi * 150 * t))[:, None]
        if measure(h)["hum"]["hz"] != 50: fails.append("50 Hz hum not found")
        y, i = loud(x, -14)
        if abs(i["lufs"] + 14) > .3 or i["true_peak"] > -1: fails.append(f"loudness {i}")
    except (ImportError, RuntimeError) as e: skipped.append(f"sound checks ({e})")
    return {"status": "ok" if not fails else "fail", "failures": fails, "skipped": skipped}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--json", action="store_true"); sub = ap.add_subparsers(dest="cmd")
    a = sub.add_parser("measure"); b = sub.add_parser("run"); b.add_argument("--out", required=True); b.add_argument("--mode", choices=list(MODES), default="natural"); b.add_argument("--lufs", type=float); b.add_argument("--mux")
    for p in (a, b): p.add_argument("audio"); p.add_argument("--cuts", help="scene cuts in seconds; auto reads them from the picture", default="auto"); p.add_argument("--json", action="store_true")
    o = ap.parse_args(argv)
    try:
        if o.selftest: r = selftest()
        elif o.cmd:
            x, _ = read(o.audio); cuts = scene_cuts(o.audio) if o.cuts == "auto" and Path(o.audio).suffix.lower() in (".mp4", ".mov", ".mkv", ".webm") else [float(v) for v in o.cuts.split(",") if v and v != "auto"]
            if o.cmd == "measure": r = {"status": "ok", "cuts": cuts, **measure(x, cuts)}
            else:
                if Path(o.out).resolve() == Path(o.audio).resolve(): raise ValueError("write to a new file: the source is never overwritten")
                y, i = clean(x, cuts, o.mode, o.lufs); write(o.out, y); r = {"status": "ok", "wav": o.out, "cuts": cuts, **i}
                if o.mux: r |= mux(o.audio, o.out, o.mux)
        else: ap.print_help(); return 2
    except (OSError, ValueError, RuntimeError, ImportError) as e: r = {"status": "error", "error": f"{type(e).__name__}: {e}"}
    print(json.dumps(r, ensure_ascii=False)); return 0 if r["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
