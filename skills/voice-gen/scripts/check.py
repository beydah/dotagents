#!/usr/bin/env python3
"""Checks a voice recording in numbers: words, lips, identity, and that nothing else changed.

  check.py words a.wav [b.wav ...] --lang tr --expect "the sentence" [--span 37.6-41.6] [--out words.json]
  check.py lips in.mp4 --mouth 378,862 --face 330 --span 37.7-41.3 [--letters letters.json] [--sheet mouths.png]
  check.py voice new.wav --known original.wav [--span 37.7-40.9]
  check.py same old.mp4 new.mp4 [--except 37.7-40.9]

words   transcribes again (faster-whisper; --pkg-dir or VOICE_GEN_PKG when it lives outside Python) and lists missing, extra and doubtful words
lips    how far the mouth is open in every frame and when it closes; with --letters it says how many ms p, b and m miss the closed lips.
        --mouth is the middle of the mouth in the first frame of the span (x,y in pixels), --face the width of the face there
voice   compares short windows with the speaker's own clean ones; the limit comes from that speaker, not from a table
A number never replaces ears: say that it was measured, not heard."""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from splice import SR, ffmpeg, pair, picture_md5, read, seconds  # noqa: E402

KIT = Path(os.environ.get("VOICE_GEN_HOME", Path.home() / ".cache" / "voice-gen"))
SPEAKER = KIT / "models" / "campplus_zh_en_advanced.onnx"
EARLY, LATE = 45, 125                                    # ms: when sound against picture is noticed (ITU-R BT.1359)
LIP_LIMIT = 45                                           # ms a closed-lip sound may sit away from the closed lips, after the scene's own delay


# ---------------------------------------------------------------- words

def plain(text): return re.sub(r"[^\w\s]", "", text.replace("I", "ı").replace("İ", "i").replace("’", "'").lower()).split()


def together(words):
    """'Park' + "'ın" is one word"""
    out = []
    for a, b, w, p in words:
        if out and re.match(r"^['’]", w): q = out[-1]; out[-1] = [q[0], b, q[2] + w, min(q[3], p)]
        else: out.append([a, b, w, p])
    return out


def compare(expected, words):
    """expected text against heard words"""
    want = plain(expected); heard = [(plain(w[2]) or [""])[0] for w in words]; missing, extra, changed, good = [], [], [], []
    for op, a0, a1, b0, b1 in difflib.SequenceMatcher(None, want, heard, autojunk=False).get_opcodes():
        if op == "equal": good += [words[k][3] for k in range(b0, b1)]
        elif op == "delete": missing += want[a0:a1]
        elif op == "insert": extra += [{"word": words[k][2], "at": words[k][0]} for k in range(b0, b1)]
        elif "".join(want[a0:a1]) == "".join(heard[b0:b1]): good += [min(words[k][3] for k in range(b0, b1))] * (a1 - a0)   # only split differently
        else: changed.append({"wanted": " ".join(want[a0:a1]), "heard": " ".join(heard[b0:b1]), "at": words[b0][0]})
    right = len(good) / max(1, len(want)); return {"right": round(right, 3), "score": round(100 * right * (sum(good) / len(good) if good else 0) - 5 * len(extra), 1), "missing": missing, "extra": extra, "changed": changed, "pass": right == 1 and not extra}


def doubtful(words):
    """words the model is unsure of, and words far slower or faster than this speaker: a stretched word can hide a repeated syllable"""
    pace = sorted((b - a) / max(1, len(re.sub(r"\W", "", w))) for a, b, w, _ in words); mid = pace[len(pace) // 2] if pace else 0; out = []
    for a, b, w, p in words:
        n = max(1, len(re.sub(r"\W", "", w))); r = (b - a) / n / (mid or 1); why = [f"confidence {p:.2f}"] * int(p < .6) + [f"{r:.1f}x the usual length"] * int(n > 3 and not .45 < r < 2.2)
        if why: out.append({"word": w, "at": round(a, 2), "why": ", ".join(why)})
    return out


def listen(items, lang, model="medium", pkg=None, prompt=None, beam=5):
    """[(samples 16 kHz, offset), ...] -> word lists. One model for all: loading it is the slow part"""
    if pkg := pkg or os.environ.get("VOICE_GEN_PKG"): sys.path.insert(0, pkg)
    try: from faster_whisper import WhisperModel
    except ImportError as e: raise RuntimeError("faster-whisper is not installed; give its folder with --pkg-dir or VOICE_GEN_PKG") from e
    m = WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=max(4, (os.cpu_count() or 8) // 2)); out = []
    for x, t0 in items:
        seg, _ = m.transcribe(x, language=lang, word_timestamps=True, beam_size=beam, temperature=0, condition_on_previous_text=False, initial_prompt=prompt, no_speech_threshold=None, log_prob_threshold=None)
        out.append(together([[round(float(w.start) + t0, 3), round(float(w.end) + t0, 3), w.word.strip(), round(float(w.probability), 3)] for s in seg for w in s.words]))
    return out


def low(path, span=None):
    import soxr
    x, _ = read(path) if isinstance(path, (str, Path)) else (path, SR); m = x.mean(1); a, b = span or (0, len(m) / SR); m = m[int(a * SR):int(b * SR)]; p = abs(m).max() or 1; return soxr.resample(m * min(4, .7 / p), SR, 16000).astype("float32"), a


# ---------------------------------------------------------------- lips

def mouth(video, xy, face, span):
    """opening (0-1) and width of the mouth in every frame. Eyes and nose are followed through turns and size changes; the mouth is read below them"""
    import numpy as np
    from scipy.ndimage import gaussian_filter, map_coordinates
    info = subprocess.run([ffmpeg(), "-nostdin", "-hide_banner", "-i", str(video)], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr
    fps = float(re.search(r"([\d.]+) fps", info)[1]); W, H = map(int, re.search(r"Video:.*?(\d{3,5})x(\d{3,5})", info).groups()); z = 165 / face; hw, up, dn = 1.5 * face, 1.75 * face, 1.2 * face
    x0, y0 = int(max(0, xy[0] - hw)) // 2 * 2, int(max(0, xy[1] - up)) // 2 * 2; w, h = int(min(W, xy[0] + hw) - x0) // 2 * 2, int(min(H, xy[1] + dn) - y0) // 2 * 2; ow, oh = int(w * z) // 2 * 2, int(h * z) // 2 * 2
    raw = subprocess.run([ffmpeg(), "-nostdin", "-v", "error", "-ss", f"{span[0]:.4f}", "-t", f"{span[1] - span[0]:.4f}", "-i", str(video), "-vf", f"crop={w}:{h}:{x0}:{y0},scale={ow}:{oh}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    F = np.frombuffer(raw, np.uint8).reshape(-1, oh, ow, 3).astype("f"); n = len(F)
    if not n: raise ValueError("no frames in this span")
    g = np.array([gaussian_filter(f.mean(2), 1) for f in F]); v_, u_ = np.mgrid[-98:-22:2, -52:54:2].astype("f")
    def grab(im, p): c, s = np.cos(p[2]) * p[3], np.sin(p[2]) * p[3]; return map_coordinates(im, [p[1] + s * u_ + c * v_, p[0] + c * u_ - s * v_], order=1, mode="nearest")
    def like(im, p): q = grab(im, p); return float(((q - q.mean()) / (q.std() + 1e-3) * T).mean())
    p = ((xy[0] - x0) * ow / w, (xy[1] - y0) * oh / h, 0.0, 1.0); T = grab(g[0], p); T = (T - T.mean()) / (T.std() + 1e-3); path = [(1.0, p)]; v = (0, 0)
    for i in range(1, n):
        p = path[-1][1]; q = (p[0] + v[0], p[1] + v[1], p[2], p[3]); best = (like(g[i], q), q)
        for da, dz, dx in ((.105, .04, 6), (.052, .02, 3), (.026, .01, 1.5), (.012, .005, .7)):                    # coarse to fine
            for _ in range(12):
                was = best[0]; b = best[1]
                for d in [(dx, 0, 0, 0), (-dx, 0, 0, 0), (0, dx, 0, 0), (0, -dx, 0, 0), (0, 0, da, 0), (0, 0, -da, 0), (0, 0, 0, dz), (0, 0, 0, -dz), (dx, dx, 0, 0), (dx, -dx, 0, 0), (-dx, dx, 0, 0), (-dx, -dx, 0, 0)]:
                    q = tuple(k + e for k, e in zip(b, d)); s = like(g[i], q)
                    if s > best[0]: best = (s, q)
                if best[0] == was: break
        v = ((best[1][0] - p[0]) * .5, (best[1][1] - p[1]) * .5); path.append(best)
    vv, uu = np.mgrid[-28:42, -48:48].astype("f"); C = []
    for f, (_, p) in zip(F, path): c, s = np.cos(p[2]) * p[3], np.sin(p[2]) * p[3]; Y, X = p[1] + s * uu + c * vv, p[0] + c * uu - s * vv; C.append(np.stack([map_coordinates(f[..., k], [Y, X], order=1, mode="nearest") for k in range(3)], 2))
    C = np.array(C); L = C.mean(3); sat = (C.max(3) - C.min(3)) / (C.max(3) + 1); skin = np.percentile(L, 70, axis=(1, 2))[:, None, None]; red = C[..., 0] / (C[..., 1] + C[..., 2] + 1); base = np.median(red, axis=(1, 2))[:, None, None]
    E = ((uu / 36) ** 2 + ((vv - 5) / 24) ** 2) < 1; teeth, dark = (sat < .27) & (L > .6 * skin), L < .42 * skin; inner = (teeth | dark) & E; lips = ((red > base * 1.10) | teeth | dark) & E
    a = np.sqrt(inner.sum((1, 2))); a = a / (np.percentile(a, 95) + 1e-6); wide = np.array([np.ptp(np.where(k.sum(0) > 4)[0]) if (k.sum(0) > 4).any() else 0 for k in lips]); first = np.ceil(span[0] * fps - .01) / fps; return first + np.arange(n) / fps, a, wide, [round(s, 2) for s, _ in path], C


def closed(t, a, least=2, limit=.27):
    """[(first, last)] frame times with the lips together; one single frame does not count, a round mouth looks like that too"""
    out = []; run = []
    for k, v in enumerate(list(a) + [1]):
        if v < limit: run.append(k)
        elif run:
            if len(run) >= least: out.append((round(float(t[run[0]]), 3), round(float(t[run[-1]]), 3)))
            run = []
    return out


def match(shut, letters, span, lag=None):
    """p, b and m against the closed lips. The scene's own delay (sound after picture) is taken out first"""
    near, pairs = [], []
    for q in letters:
        if q["p"] not in "pbm" or not span[0] <= (q["s"] + q["e"]) / 2 <= span[1] + .15: continue
        if near and q["s"] - near[-1]["e"] < .02: near[-1] = {**near[-1], "p": near[-1]["p"] + q["p"], "e": q["e"]}     # "pm" is one closing of the lips
        else: near.append(q)
    for q in near:
        c = (q["s"] + q["e"]) / 2; r = [(c - (a + b) / 2, a) for a, b in shut]
        if r: d = min(r, key=lambda v: abs(v[0] - (lag if lag is not None else .07))); pairs.append((q, d))
    fit = sorted(d[0] for _, d in pairs if -EARLY / 1000 <= d[0] <= LATE / 1000); lag = lag if lag is not None else fit[len(fit) // 2] if fit else .07; rows, used = [], set()
    for q, d in pairs: off = round((d[0] - lag) * 1000); rows.append({"letter": q["p"], "word": q.get("w", ""), "at": round(q["s"], 2), "lips_at": d[1], "off_ms": off, "ok": abs(off) <= LIP_LIMIT}); used.add(d[1]) if abs(off) <= LIP_LIMIT else None
    return {"scene_delay_ms": round(lag * 1000), "sounds": rows, "lips_without_sound": [c for c in shut if c[0] not in used], "pass": all(r["ok"] for r in rows)}


# ---------------------------------------------------------------- identity and the rest

def voices(items):
    import numpy as np
    if not SPEAKER.is_file(): raise RuntimeError("the voice model is missing: voice_gen.py setup --write")
    sys.path.insert(0, str(KIT / "py")); import sherpa_onnx as so
    e = so.SpeakerEmbeddingExtractor(so.SpeakerEmbeddingExtractorConfig(model=SPEAKER.as_posix(), num_threads=4)); out = []
    for z in items: s = e.create_stream(); s.accept_waveform(16000, z); s.input_finished(); v = np.array(e.compute(s)); out.append(v / np.linalg.norm(v))
    return np.array(out)


def windows(x, a=0.0, b=None, size=2.0, step=1.0):
    """talking windows only"""
    import numpy as np
    z, _ = low(x); b = b or len(z) / 16000; f = [(t, z[int(t * 16000):int((t + size) * 16000)]) for t in np.arange(a, max(a + .01, b - size + .01), step)]; f = [(t, w) for t, w in f if len(w) >= size * 15900]; lv = [10 * np.log10((w ** 2).mean() + 1e-12) for _, w in f]; return [q for q, l in zip(f, lv) if l > max(lv) - 9] if f else []


def identity(new, known, span=None):
    """each new window against the middle of the known ones; the limit is what this speaker reaches with their own voice"""
    import numpy as np
    k = windows(known); a, b = (max(0, span[0] - .6), span[1] + .6) if span else (0, None); n = windows(new, a, b)
    if len(k) < 4 or not n: raise ValueError("too little speech: at least 4 windows of 2 s of the known voice are needed")
    E = voices([w for _, w in k] + [w for _, w in n]); K, N = E[:len(k)], E[len(k):]; own = np.array([float(v @ (m / np.linalg.norm(m))) for i, v in enumerate(K) for m in [np.delete(K, i, 0).mean(0)]]); c = K.mean(0); c /= np.linalg.norm(c); s = N @ c; limit = float(own.min() - .03)
    return {"known_windows": len(k), "own_range": [round(float(own.min()), 2), round(float(own.max()), 2)], "limit": round(limit, 2), "worst": {"at": round(float(n[int(s.argmin())][0]), 1), "like": round(float(s.min()), 2)}, "mean": round(float(s.mean()), 2), "pass": bool(s.min() >= limit)}


def same(old, new, spans):
    import numpy as np
    a, b = read(old)[0], read(new)[0]; n = min(len(a), len(b)); k = np.ones(n, bool)
    for s, e in spans: k[max(0, int((s - .03) * SR)):int((e + .03) * SR)] = False
    d = float(20 * np.log10((a[:n][k] - b[:n][k]).std() / (a[:n][k].std() + 1e-12) + 1e-9)); video = [Path(p).suffix.lower() in (".mp4", ".mov", ".mkv", ".webm") for p in (old, new)]
    r = {"outside_difference_db": round(d, 1), "seconds": [seconds(old), seconds(new)], "picture_same": picture_md5(old) == picture_md5(new) if all(video) else None}; r["pass"] = d < -35 and r["picture_same"] is not False and abs(r["seconds"][0] - r["seconds"][1]) < .05; return r


def selftest():
    fails = []; w = lambda *q: [[i, i + .5, t, .9] for i, t in enumerate(q)]
    if not compare("Hyde Park'ın yemyeşil yolları", together([[0, 1, "Hyde", .9], [1, 2, "Park", .9], [2, 3, "'ın", .8], [3, 4, "yemyeşil", .9], [4, 5, "yolları.", .9]]))["pass"]: fails.append("same sentence not accepted")
    r = compare("istediğinizde ise", w("istediğinizde", "izde", "ise"))
    if r["pass"] or not r["extra"]: fails.append("extra word not found")
    if compare("ünlü eserler", w("ümlü", "eserler"))["changed"][0]["heard"] != "ümlü": fails.append("changed word not found")
    if closed([0, .1, .2, .3, .4, .5], [1, .1, .1, 1, .1, 1]) != [(.1, .2)]: fails.append("closed lips")
    m = match([(1.0, 1.05), (2.0, 2.05)], [{"p": "m", "s": 1.07, "e": 1.13}, {"p": "b", "s": 1.95, "e": 2.01}], (.5, 2.5), .07)
    if [q["ok"] for q in m["sounds"]] != [True, False]: fails.append(f"lip offsets {m}")
    return {"status": "ok" if not fails else "fail", "failures": fails}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--json", action="store_true"); sub = ap.add_subparsers(dest="cmd")
    w = sub.add_parser("words"); w.add_argument("audio", nargs="+"); w.add_argument("--lang", default="tr"); w.add_argument("--expect"); w.add_argument("--span"); w.add_argument("--out"); w.add_argument("--model", default="medium"); w.add_argument("--pkg-dir"); w.add_argument("--prompt"); w.add_argument("--beam", type=int, default=5)
    l = sub.add_parser("lips"); l.add_argument("video"); l.add_argument("--mouth", required=True); l.add_argument("--face", type=float, required=True); l.add_argument("--span", required=True); l.add_argument("--letters"); l.add_argument("--lag", type=float, help="delay of the scene in ms, when known"); l.add_argument("--sheet"); l.add_argument("--out", help="opening and width of every frame as json")
    v = sub.add_parser("voice"); v.add_argument("audio"); v.add_argument("--known", required=True); v.add_argument("--span")
    s = sub.add_parser("same"); s.add_argument("old"); s.add_argument("new"); s.add_argument("--except", dest="skip", default="")
    for p in (w, l, v, s): p.add_argument("--json", action="store_true")
    o = ap.parse_args(argv)
    try:
        if o.selftest: r = selftest()
        elif o.cmd == "words":
            span = pair(o.span); got = listen([low(a, span) for a in o.audio], o.lang, o.model, o.pkg_dir, o.prompt, o.beam); res = []
            for a, q in zip(o.audio, got): res.append({"file": a, "text": " ".join(k[2] for k in q), **(compare(o.expect, q) if o.expect else {}), "doubtful": doubtful(q)})
            if o.out: Path(o.out).write_text(json.dumps(got[0], ensure_ascii=False), encoding="utf-8")
            r = {"status": "ok" if all(k.get("pass", True) for k in res) else "warn", "results": sorted(res, key=lambda k: -k.get("score", 0)) if o.expect else res}
        elif o.cmd == "lips":
            span = pair(o.span); t, a, wide, q, C = mouth(o.video, [float(k) for k in o.mouth.split(",")], o.face, span); shut = closed(t, a); r = {"status": "ok", "frames": len(t), "tracking": min(q), "closed": shut, "note": "" if min(q) > .6 else "the face was lost: give the mouth again, or split the span at the head turn"}
            if o.letters: r |= match(shut, json.loads(Path(o.letters).read_text(encoding="utf-8")), span, None if o.lag is None else o.lag / 1000); r["status"] = "ok" if r["pass"] and not r["note"] else "warn"
            if o.out: Path(o.out).write_text(json.dumps({"t": [round(float(k), 3) for k in t], "open": [round(float(k), 3) for k in a], "wide": [int(k) for k in wide]}), encoding="utf-8")
            if o.sheet:
                import numpy as np
                from PIL import Image
                n = 12; S = np.vstack([np.hstack([C[i * n + j] if i * n + j < len(C) else C[0] * 0 for j in range(n)]) for i in range((len(C) - 1) // n + 1)]); Image.fromarray(np.clip(S, 0, 255).astype("u1")).save(o.sheet)
        elif o.cmd == "voice": r = identity(o.audio, o.known, pair(o.span)); r = {"status": "ok" if r["pass"] else "warn", **r}
        elif o.cmd == "same": r = same(o.old, o.new, [pair(k) for k in o.skip.split(",") if k]); r = {"status": "ok" if r["pass"] else "fail", **r}
        else: ap.print_help(); return 2
    except (OSError, ValueError, RuntimeError, ImportError, TypeError) as e: r = {"status": "error", "error": f"{type(e).__name__}: {e}"}
    print(json.dumps(r, ensure_ascii=False)); return 0 if r["status"] in ("ok", "warn") else 1


if __name__ == "__main__":
    sys.exit(main())
