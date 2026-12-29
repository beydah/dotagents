#!/usr/bin/env python3
"""Final sound of a video: places effects on frames, ducks the music under the voice, sets the loudness, adds it to the picture.

Reads one spec (templates/spec.toon): the music file (music-gen or licensed), the voice (the video's own sound or a file) and a
cue list. Every cue puts the effect's anchor on the event. The picture is copied, never re-encoded; sources are never overwritten.

Usage:
  audio_mix.py spec.toon --out mix.wav [--mux out.mp4] [--lufs -14] [--stems DIR] [--json]
  audio_mix.py --selftest [--json]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
SR = 48000
BED = -20.0          # music without voice, LUFS inside the mix before the final gain
VOICE = -16.0
BURIED, LOUD = -9.0, 14.0   # dB of an effect against everything else in its own band


def load(path, name):
    if not path.is_file():
        raise RuntimeError(f"{path.name} not found: install the music-gen skill next to this one")
    spec = importlib.util.spec_from_file_location(name, path); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    return mod


def meters(): return load(SCRIPTS.parents[1] / "music-gen" / "scripts" / "render.py", "music_gen_render")   # lufs, true_peak, filters: one copy
def effects(): return load(SCRIPTS / "sfx.py", "audio_gen_sfx")


def ffmpeg():
    if exe := shutil.which("ffmpeg"):
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def decode(path):
    import numpy as np
    r = subprocess.run([ffmpeg(), "-nostdin", "-v", "error", "-i", str(path), "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if r.returncode or not r.stdout:
        raise ValueError(f"no readable sound in {Path(path).name}: {r.stderr.decode(errors='replace').strip()[-160:]}")
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).T.astype(float)


def validate(spec, kinds):
    errs = []; dur = spec.get("duration")
    if not isinstance(dur, (int, float)) or dur <= 0:
        return ["duration must be a positive number"]
    for i, c in enumerate(spec.get("sfx") or []):
        if c.get("kind") not in kinds:
            errs.append(f"sfx[{i}] unknown kind {c.get('kind')}")
        if not isinstance(c.get("t"), (int, float)) or not 0 <= c["t"] <= dur:
            errs.append(f"sfx[{i}] t outside 0..duration")
    return errs


def fit(x, n):
    import numpy as np
    return x[:, :n] if x.shape[1] >= n else np.pad(x, ((0, 0), (0, n - x.shape[1])))


def follower(x, attack, release):
    """Smoothed level of a signal at 1 kHz, back at audio rate."""
    import numpy as np
    h = SR // 1000; e = np.sqrt(np.add.reduceat((x ** 2).mean(0), np.arange(0, x.shape[1], h)) / h); up, down = np.exp(-1 / attack), np.exp(-1 / release); y = 0.0; out = np.empty(len(e))
    for i, v in enumerate(e):
        c = up if v > y else down; y = c * y + (1 - c) * v; out[i] = y
    return np.interp(np.arange(x.shape[1]), np.arange(len(e)) * h, out)


def mix(spec, base=Path(".")):
    import numpy as np
    from pedalboard import Compressor, Limiter, Pedalboard
    R, F = meters(), effects(); K = F.kinds(); N = int(round(float(spec["duration"]) * SR)); fps = float(spec.get("fps") or 30); zero = lambda: np.zeros((2, N)); warn = []
    path = lambda p: Path(p) if Path(p).is_absolute() else base / p
    voice = zero(); src = spec.get("voice")
    if src:
        voice = fit(decode(path(spec["video"] if src == "video" else src)), N)
        if spec.get("voice_clean", src != "video"):    # a finished video keeps its sound; a raw recording gets the basic chain
            v = R.hp(voice, 80, 2); v = v - .35 * R.bp(v, 220, 400, 1); hiss = R.hp(v, 5500, 2); lvl = follower(hiss, 2, 60); hot = np.maximum(1, lvl / (np.percentile(lvl, 95) + 1e-9)); v = v - hiss * (1 - 1 / hot)
            voice = Pedalboard([Compressor(-24, 2.2, 8, 160)])((v * 10 ** ((VOICE - 2 - R.lufs(v)) / 20)).astype("float32"), SR).astype(float)
        if (l := R.lufs(voice)) > -60:
            voice = voice * 10 ** ((VOICE - l) / 20)
        else:
            warn.append("the voice track is silent")
    music = zero()
    if spec.get("music"):
        m = decode(path(spec["music"])); at = int(float(spec.get("music_at") or 0) * SR); m = m * 10 ** ((BED + float(spec.get("music_db") or 0) - R.lufs(m)) / 20)
        m = m[:, :N - at]; music[:, at:at + m.shape[1]] = m
        if at + m.shape[1] >= N and np.abs(m[:, -480:]).max() > .003:
            k = min(m.shape[1], int(1.2 * SR)); music[:, -k:] *= np.cos(np.linspace(0, np.pi / 2, k)) ** 1.3; warn.append("the music ran past the end and was faded")
    fx = zero(); placed = []; used = {}
    for i, c in enumerate(sorted(spec.get("sfx") or [], key=lambda c: c["t"])):
        k = K[c["kind"]]; take = used[c["kind"]] = used.get(c["kind"], 0) + 1
        x, anchor = F.make(c["kind"], int(spec.get("seed") or 1) * 50 + take, c.get("len") or None, int(spec.get("key_root") or 60), int(c.get("degree") or 0), int(c.get("octave") or 0))
        if spec.get("no_repeat_note") is not False and take % 3 == 0:
            x = x * 10 ** (-1.2 / 20)
        x = x * 10 ** ((BED + 20 - 2 + float(k["db"]) + float(c.get("db") or 0)) / 20); p = float(c.get("pan") or 0)
        x = np.vstack([x[0] * np.cos((p + 1) * np.pi / 4), x[1] * np.sin((p + 1) * np.pi / 4)]) * 1.414
        s = int(round((c["t"] - anchor) * SR)); late = max(0, -s); x = x[:, late:]; s = max(0, s); x = x[:, :N - s]
        if late > .3 * anchor * SR and late:
            warn.append(f"{c['kind']} at {c['t']} s starts before the video: {late / SR:.2f} s cut")
        one = zero(); one[:, s:s + x.shape[1]] = x; fx += one; placed.append((c, k, s, x))
    if spec.get("voice"):                              # voice opens a door in the music: level and the speech band
        e = follower(R.bp(voice, 200, 4000, 1), 10, 300); g = np.clip(e / (.35 * np.percentile(e, 90) + 1e-9), 0, 1); depth = float(spec.get("duck_db") or 9)
        music = music * 10 ** (-depth * g / 20); music = music - .35 * R.bp(music, 1400, 3400, 1) * g
        fx = fx * 10 ** (-3 * g / 20)
    big = follower(sum((np.pad(x, ((0, 0), (s, N - s - x.shape[1]))) for c, k, s, x in placed if c["kind"] in ("impact", "boom")), zero()), 5, 250)
    music = music * 10 ** (-4 * np.clip(big / .05, 0, 1) / 20)
    x = voice + music + fx; report = []
    for c, k, s, y in placed:                          # can the effect be heard at its moment?
        a, b = s, min(N, s + max(y.shape[1], 1)); w = min(b - a, int(.35 * SR)); m0 = int(np.argmax(R.sig.fftconvolve((y ** 2).mean(0), np.ones(960), "same"))) if y.shape[1] else 0
        lo = max(0, m0 - w // 2); seg = y[:, lo:lo + w].mean(0); rest = (x - 0)[:, a + lo:a + lo + w].mean(0)[:len(seg)] - seg
        f, p1 = R.sig.welch(seg, SR, nperseg=min(2048, max(256, len(seg)))) ; _, p2 = R.sig.welch(rest, SR, nperseg=min(2048, max(256, len(rest)))); band = p1 > p1.max() * .1
        d = float(10 * np.log10(p1[band].sum() / (p2[band].sum() + 1e-14) + 1e-9)); quiet = np.sqrt((rest ** 2).mean()) < 10 ** (-60 / 20)
        note = "" if quiet or BURIED <= d <= LOUD or c["kind"] in ("air", "room") else "buried: raise db or remove it" if d < BURIED else "sticks out: lower db"
        report.append({"t": c["t"], "frame": round(c["t"] * fps), "kind": c["kind"], "over_mix_db": None if quiet else round(d, 1), "note": note})
    target = float(spec.get("target_lufs") or -14)
    if np.abs(x).max() < 1e-4:
        raise ValueError("the mix is silent: give music, voice or effects")
    for _ in range(3):
        x = x * 10 ** ((target - R.lufs(x)) / 20)
        if R.true_peak(x) <= -1.5:
            break
        x = Pedalboard([Limiter(-2.0, 120)])(x.astype("float32"), SR).astype(float)
    if (tp := R.true_peak(x)) > -1.4:
        x = x * 10 ** ((-1.5 - tp) / 20)
    return x, {"voice": voice, "music": music, "sfx": fx}, {"lufs": round(R.lufs(x), 2), "true_peak": round(R.true_peak(x), 2), "seconds": round(N / SR, 3), "cues": report, "warnings": warn}


def mux(video, wav, out):
    if Path(video).resolve() == Path(out).resolve():
        raise ValueError("write to a new file: the source video is never overwritten")
    r = subprocess.run([ffmpeg(), "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(video), "-i", str(wav), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k",
                        "-movflags", "+faststart", str(out)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise ValueError("ffmpeg: " + r.stderr.strip()[-300:])
    s = subprocess.run([ffmpeg(), "-nostdin", "-hide_banner", "-i", str(out), "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    i, p = re.findall(r"I:\s+(-?[\d.]+) LUFS", s), re.findall(r"Peak:\s+(-?[\d.]+) dBFS", s)
    return {"mp4": str(out), "mp4_lufs": float(i[-1]) if i else None, "mp4_true_peak": float(p[-1]) if p else None}


def selftest():
    fails, skipped = [], []
    try:
        K = effects().kinds()
        if validate({"duration": 5, "sfx": [{"t": 1, "kind": "bell"}]}, K) or not validate({"duration": 5, "sfx": [{"t": 9, "kind": "quack"}]}, K):
            fails.append("validation")
        import numpy as np, scipy, pedalboard  # noqa: F401,E401
        x, st, info = mix({"duration": 4, "target_lufs": -16, "sfx": [{"t": 1.5, "kind": "whoosh"}, {"t": 2.0, "kind": "impact"}]})
        e = effects().sig.fftconvolve((st["sfx"][:, :int(1.9 * SR)] ** 2).mean(0), np.ones(960), "same"); at = float(e.argmax()) / SR
        if abs(at - 1.5) > .12:
            fails.append(f"whoosh peak at {at:.2f} s instead of 1.5 s")
        if x.shape[1] != 4 * SR or info["true_peak"] > -1.3:
            fails.append(f"master {info}")
    except ImportError as e:
        skipped.append(f"sound checks ({e.name} not installed)")
    except RuntimeError as e:
        skipped.append(str(e))
    return {"status": "ok" if not fails else "fail", "selftest": "audio_mix.py", "failures": fails, "skipped": skipped}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", nargs="?", type=Path); ap.add_argument("--out", default="mix.wav"); ap.add_argument("--mux"); ap.add_argument("--lufs", type=float); ap.add_argument("--stems")
    ap.add_argument("--json", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        res = selftest()
    else:
        if not a.spec:
            ap.error("spec required")
        try:
            F = effects(); text = a.spec.read_text(encoding="utf-8"); spec = F.toon().loads(text) if a.spec.suffix == ".toon" else json.loads(text)
            if a.lufs is not None:
                spec["target_lufs"] = a.lufs
            if bad := validate(spec, F.kinds()):
                res = {"status": "error", "errors": bad}
            else:
                x, stems, info = mix(spec, a.spec.parent); meters().write(a.out, x); res = {"status": "warn" if info["warnings"] or any(c["note"] for c in info["cues"]) else "ok", "wav": a.out} | info
                if a.stems:
                    Path(a.stems).mkdir(parents=True, exist_ok=True); [meters().write(Path(a.stems) / f"{k}.wav", v) for k, v in stems.items()]
                if a.mux:
                    v = Path(spec["video"]); res |= mux(v if v.is_absolute() else a.spec.parent / v, a.out, a.mux)
        except (ValueError, OSError, RuntimeError, ImportError, KeyError) as e:
            res = {"status": "error", "errors": [f"{type(e).__name__}: {e}"]}
    print(json.dumps(res, ensure_ascii=False) if a.json else json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["status"] in ("ok", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
