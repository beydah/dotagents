#!/usr/bin/env python3
"""voice-gen: repairs words with the speaker's own sounds, cleans speech, cuts a voice reference.

  voice_gen.py setup [--write]                           what is installed; --write downloads the small kit (about 40 MB + runtime), ask first
  voice_gen.py fix brief.toon --out run [--listen]       three options for every wrong place, ranked, with a page to compare them
  voice_gen.py apply run --pick unlu=2,canli=1 --out final.wav [--base approved.wav] [--mux out.mp4]
  voice_gen.py reference in.mp4 --words words.json --out ref.wav [--skip 37.6-41.3]     best clip to show another model this voice

Before `fix`: check.py words in.mp4 --out words.json (correct the words that must be said), then letters.py align ... --out letters.json
with --skip on the wrong sounds only. Right sounds of the wrong word are kept; the rest is borrowed from elsewhere in the recording."""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import math
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from letters import CLASS, TYPICAL_MS, find, spans, spell  # noqa: E402
from splice import SAFE_LENGTH, SR, edits, ff, fit, load, mux, pair, patch, pitch, read, repair, toon, write  # noqa: E402

KIT = Path(os.environ.get("VOICE_GEN_HOME", Path.home() / ".cache" / "voice-gen"))
BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
MODELS = [  # file, bytes, sha256, address, what for, licence
    ("dpdfnet2_48khz_hr.onnx", 10596848, "0b399f8a58dc4d70d8cd97541f5c39869406145193b957d00a03b66070944928", BASE + "speech-enhancement-models/dpdfnet2_48khz_hr.onnx", "softer background, 48 kHz", "Apache-2.0"),
    ("campplus_zh_en_advanced.onnx", 28281165, "53cab20ba8f2eb2f6e2d89ecc18e88ef3222169b61b4419cbc13666744a4574b", BASE + "speaker-recongition-models/3dspeaker_speech_campplus_sv_zh_en_16k-common_advanced.onnx", "same speaker or not", "Apache-2.0")]
RUNTIME = ["sherpa-onnx==2.0.4", "sherpa-onnx-core==2.0.4"]
VOWEL_RANGE, OTHER_RANGE = (.6, 1.6), (.8, 1.25)         # how far a borrowed sound may be stretched by the planner
OWN_PLACE = .06                                          # a piece this close to its old place is the original itself


def setup(go=False):
    todo = [m for m in MODELS if not (KIT / "models" / m[0]).is_file()]; run = not (KIT / "py" / "sherpa_onnx").is_dir()
    if go:
        (KIT / "models").mkdir(parents=True, exist_ok=True)
        if run: subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--quiet", "--target", str(KIT / "py"), *RUNTIME], check=True, stdout=sys.stderr)
        for name, _, sha, url, *_r in todo:
            data = urllib.request.urlopen(url, timeout=120).read()
            if hashlib.sha256(data).hexdigest() != sha: raise ValueError(f"{name}: the file is not the pinned one; nothing was saved")
            (KIT / "models" / name).write_bytes(data)
        return setup()
    have = lambda m: bool(__import__("importlib.util").util.find_spec(m)); return {"status": "ok", "folder": str(KIT), "ready": not todo and not run, "missing": [{"file": m[0], "mb": round(m[1] / 1e6, 1), "for": m[4], "licence": m[5], "from": m[3]} for m in todo] + ([{"file": " ".join(RUNTIME), "mb": 21, "for": "runs the two models", "licence": "Apache-2.0", "from": "PyPI"}] if run else []),
                                                                                     "praat": have("parselmouth"), "python_packages": {m: have(m) for m in ("numpy", "scipy", "librosa", "soundfile", "soxr")}}


# ---------------------------------------------------------------- planner

def melody(mid, a, b):
    """pitch line of the recording between a and b, holes filled, small jumps smoothed"""
    import numpy as np
    from scipy.signal import medfilt
    a0 = max(0, a - .5); f, hop = pitch(mid[int(a0 * SR):int((b + .5) * SR)], SR); t = a0 + np.arange(len(f)) * hop; v = f > 0
    if v.sum() < 8: return lambda s: None
    l = np.interp(t, t[v], medfilt(np.log(f[v]), 5)); l = np.convolve(np.pad(l, 6, "edge"), np.hanning(13) / np.hanning(13).sum(), "valid"); return lambda s: float(np.exp(np.interp(s, t, l)))


def loudness_near(rows, t, w, own=None):
    """usual vowel level around a moment"""
    v = sorted(q["db"] for q in rows if CLASS.get(q["p"]) == "V" and abs(q["s"] - t) < w and q["e"] - q["s"] > .03 and not (own and own[0] <= q["s"] < own[1])); return v[len(v) // 2] if v else None


def quiet(mid, near, cuts=(), size=.12):
    """most silent stretch of the same scene, for the room sound"""
    import numpy as np
    a = max([0, *[c for c in cuts if c <= near]]); b = min([len(mid) / SR, *[c for c in cuts if c > near]]); a, b = max(a + .03, near - 9), min(b - .03, near + 9); n = int(.01 * SR); z = mid[int(a * SR):int(b * SR)]; e = (z[:len(z) // n * n].reshape(-1, n) ** 2).mean(1); k = int(size / .01)
    if len(e) <= k: return None
    s = np.convolve(e, np.ones(k), "valid"); i = int(s.argmin()); return [round(a + i * .01, 3), round(a + i * .01 + size, 3)]


def pace(rows):
    """how long this speaker's letters are against the usual lengths"""
    v = sorted((q["e"] - q["s"]) * 1000 / TYPICAL_MS[CLASS[q["p"]]] for q in rows if q["p"] != "_" and not q["bad"]); return v[len(v) // 2] if v else 1.0


def timeline(rows, want, a, b):
    """when every wanted letter should sound: the letter times of this very place. A letter that was dragged or swallowed, or another
    text, falls back to the speaker's usual lengths; then the word may end early"""
    here = [q for q in rows if q["p"] != "_" and a - .03 <= (q["s"] + q["e"]) / 2 <= b + .03]; k = pace(rows); usual = [TYPICAL_MS[CLASS[c]] * k / 1000 for c in want]
    if [q["p"] for q in here] == want: d = [q["e"] - q["s"] if .4 < (q["e"] - q["s"]) / u < 2.2 else u for q, u in zip(here, usual)]
    else: d = usual
    if sum(d) > b - a or sum(d) > .85 * (b - a): d = [v * (b - a) / sum(d) for v in d]
    t = [a]
    for v in d: t.append(t[-1] + v)
    return t


def pieces(runs, rows, mid, a, b, want, pause=False):
    """donor runs -> pieces with length, pitch and level, and the seconds that could not be filled within the limits.
    Vowels carry the stretch, consonants stay close to their own length. Room sound only at the end, and only before a pause"""
    t = timeline(rows, want, a, b); tune = melody(mid, a, b); out = []; i = 0; goal = loudness_near(rows, (a + b) / 2, 1.2, (a, b)); idx = {q["s"]: k for k, q in enumerate(rows)}
    for run in runs:
        k = idx[run["a"]]; n = len(run["letters"]); seg = rows[k:k + n]; home = abs(seg[0]["s"] - t[i]) < OWN_PLACE; lv = loudness_near(rows, run["a"], .35); gain = 0 if home or goal is None or lv is None else max(-8, min(8, goal - lv)); part = []
        for j, q in enumerate(seg):                      # consonants next to each other stay one piece
            v = CLASS[q["p"]] == "V"
            if part and not v and not part[-1]["v"]: part[-1]["to"] = q["e"]; part[-1]["end"] = t[i + j + 1]
            else: part.append({"v": v, "from": q["s"], "to": q["e"], "at": t[i + j], "end": t[i + j + 1]})
        for j, p in enumerate(part):
            d = p["to"] - p["from"]; lo, hi = VOWEL_RANGE if p["v"] else OTHER_RANGE; n_ = max(lo * d, min(hi * d, p["end"] - p["at"])); voiced = tune(p["at"]) and any(q["hz"] and CLASS[q["p"]] in "VNLB" for q in seg if q["s"] < p["to"] and q["e"] > p["from"])
            hz = None if home or not voiced else (round(tune(p["at"])), round(tune(p["end"])))
            if hz:                                       # never further than 5 semitones from the donor
                own = [q["hz"] for q in seg if q["hz"] and CLASS[q["p"]] in "VNLB" and q["s"] < p["to"] and q["e"] > p["from"]]; m = sum(own) / len(own); hz = tuple(round(max(m / 1.33, min(m * 1.33, h))) for h in hz)
            out.append({"from": round(p["from"], 3), "to": round(p["to"], 3), "length": round(n_, 3), "hz": hz, "gain": round(gain, 1), "fade": (6 if j else 9) if d > .03 else 5, "free": p["v"], "v": p["v"], "least": lo * d, "most": hi * d, "soft": all(CLASS[q["p"]] in "NL" for q in seg if q["s"] < p["to"] - .002 and q["e"] > p["from"] + .002)})
        i += n
    rest = b - a - sum(p["length"] for p in out)
    if pause and rest > .06 and t[-1] < b - .06:         # said shorter than before: the room fills the end, not a dragged vowel
        for p in out: p["free"] = False
        for p in out[-2:]:                               # the last syllable before a pause is naturally longer
            d = min(p["most"], 1.35 * p["length"]) - p["length"] if p["v"] or p["soft"] else 0; d = max(0, min(d, rest - .04)); p["length"] = round(p["length"] + d, 4); rest -= d
        out.append({"from": "gap", "to": None, "length": round(rest, 3), "hz": None, "gain": None, "fade": 12, "free": True}); return out, 0.0
    lacking = share(out, rest)
    if not any(p["free"] for p in out): max(out, key=lambda p: p["length"])["free"] = True
    return out, lacking


def share(out, rest):
    """gives the missing (or spare) time to the sounds that still have room: vowels first, then m n l r y, then everything"""
    for kind in ("free", "soft", None):
        for _ in range(4):
            if abs(rest) < .0005: return 0.0
            room = [(p, (p["most"] - p["length"]) if rest > 0 else (p["length"] - p["least"])) for p in out if kind is None or p[kind]]; whole = sum(max(0, r) for _, r in room)
            if whole < .0005: break
            k = min(1, abs(rest) / whole)
            for p, r in room: d = max(0, r) * k * (1 if rest > 0 else -1); p["length"] = round(p["length"] + d, 4); p["free"] = p["free"] or kind == "soft"
            rest -= whole * k * (1 if rest > 0 else -1)
    return max(0.0, rest)


def word_end(rows, b):
    """does a word end here?"""
    k = [q for q in rows if q["p"] != "_"]; before = [q for q in k if (q["s"] + q["e"]) / 2 < b]; after = [q for q in k if (q["s"] + q["e"]) / 2 >= b]; return not before or not after or before[-1]["w"] != after[0]["w"]


def plan(rows, mid, e, count=3, cuts=()):
    """e: {id, start, end, say} -> up to `count` edits built from different source sounds"""
    a, b = float(e["start"]), float(e["end"]); want = spell(str(e["say"]).replace(" ", ""), e.get("say_as")); left = next((q["p"] for q in reversed(rows) if q["e"] <= a + .02), "_"); right = next((q["p"] for q in rows if q["s"] >= b - .02), "_"); tune = melody(mid, a, b)
    got = find(rows, "".join(want), left, right, tune((a + b) / 2), a, count * 6)
    if not got["options"]: raise ValueError(f"{e['id']}: this voice never says {', '.join(got['missing'])} in a usable place")
    whole, a0, b0 = want, a, b; out, seen = [], []
    for o in got["options"]:
        runs = list(o["pieces"]); want, a, b = whole, a0, b0; left, right = [], []
        while len(runs) > 1 and abs(runs[0]["a"] - a) < .03: a = runs[0]["b"]; want = want[len(runs[0]["letters"]):]; left = runs[:1]; runs = runs[1:]   # right sounds in their own place are not touched
        while len(runs) > 1 and abs(runs[-1]["b"] - b) < .03: b = runs[-1]["a"]; want = want[:-len(runs[-1]["letters"])]; right = runs[-1:]; runs = runs[:-1]
        key = (a, b, *((p["a"], p["b"]) for p in runs))
        if key in seen: continue                         # options must differ in what is heard
        seen.append(key); pause = b == b0 and next((q["p"] for q in rows if q["s"] >= b - .02), "_") == "_"; ps, lacking = pieces(runs, rows, mid, a, b, want, pause)
        for side, k in ((left, -1), (right, 0)):         # too little sound for the time: the vowel next door helps, before anything is over-stretched
            if lacking < .02 or not side or CLASS[side[0]["letters"][k]] != "V": continue
            q = next(r for r in rows if abs((r["e"] if k else r["s"]) - (side[0]["b"] if k else side[0]["a"])) < .001 and r["p"] == side[0]["letters"][k]); v = {"letters": q["p"], "a": q["s"], "b": q["e"], "from": q["w"]}
            if k: a = q["s"]; want = [q["p"], *want]; runs = [v, *runs]
            else: b = q["e"]; want = [*want, q["p"]]; runs = [*runs, v]
            ps, lacking = pieces(runs, rows, mid, a, b, want, pause)
        if lacking > .1 and b == b0 and word_end(rows, b): ps, lacking = pieces(runs, rows, mid, a, b, want, True)      # a short pause after the word beats a sound dragged to several times its length
        ed = {"id": e["id"], "start": a, "end": b, "room": quiet(mid, a, cuts), "fade": 8, "say": e["say"], "pieces": ps, "cost": o["cost"], "made_of": " + ".join(f"{p['letters']} ({p['from'].strip('.,')} {p['a']:.2f})" for p in runs)}; out.append(ed)
        if len(out) == count: break
    return out


def as_spec(source, eds, engine="auto"):
    """edits -> the flat tables of templates/repair-spec.toon"""
    txt = lambda v: "" if v is None else f"{v[0]}-{v[1]}" if isinstance(v, (tuple, list)) else v
    return {"source": str(source), "engine": engine, "edits": [{"id": e["id"], "start": e["start"], "end": e["end"], "room": txt(e["room"]), "fade": e.get("fade") or 8, "say": e["say"]} for e in eds],
            "pieces": [{"edit": e["id"], "from": p["from"], "to": txt(p.get("to")), "length": txt(p.get("length")), "hz": txt(p.get("hz")), "gain": txt(p.get("gain")), "fade": txt(p.get("fade")), "free": "yes" if p.get("free") else ""} for e in eds for p in e["pieces"]]}


def around(words, a, b, most=4):
    """what to listen to again: from pause to pause around the edit. -> (from, to), expected words, positions of the edited words"""
    i = [k for k, w in enumerate(words) if w[1] > a and w[0] < b]; i0, i1 = min(i), max(i); pause = lambda k: words[k][2][-1:] in ".!?," or words[k + 1][0] - words[k][1] > .2
    while i0 > 0 and min(i) - i0 < most and not (pause(i0 - 1) and min(i) - i0 > 1): i0 -= 1
    while i1 < len(words) - 1 and i1 - max(i) < most and not (pause(i1) and i1 - max(i) > 1): i1 += 1
    return (max(0, words[i0][0] - .1, (words[i0 - 1][1] + words[i0][0]) / 2 if i0 else 0), (words[i1][1] + words[i1 + 1][0]) / 2 if i1 < len(words) - 1 else words[i1][1] + .3), [w[2] for w in words[i0:i1 + 1]], [k - i0 for k in i]


def judge(expected, hit, heard):
    """only the edited words and one neighbour on each side count: the window cuts other words, and other places may still be wrong"""
    import difflib

    from check import plain
    norm = lambda v: ["".join(plain(w)) for w in v]; want, got = norm(expected), norm([k[2] for k in heard]); lo, hi = max(0, hit[0] - 1), min(len(want) - 1, hit[-1] + 1); pair_, extra = {}, []; last = -1
    for op, a0, a1, b0, b1 in difflib.SequenceMatcher(None, want, got, autojunk=False).get_opcodes():
        if op == "equal": pair_.update({a0 + k: b0 + k for k in range(a1 - a0)})
        elif lo < a1 and a0 <= hi and a0 > lo - 1 and b1 - b0 > a1 - a0: extra += [heard[k][2] for k in range(b0 + a1 - a0, b1)] if a0 > 0 and a1 < len(want) else []
    zone = range(lo, hi + 1); return {"right": round(sum(k in pair_ for k in zone) / len(zone), 2), "word_right": all(k in pair_ for k in hit), "extra": extra, "sure": round(min((heard[pair_[k]][3] for k in hit), default=0), 2) if all(k in pair_ for k in hit) else 0}


def fix(brief, base, out, count=3, listen=False, pkg=None, lang="tr"):
    import check
    src = Path(brief["source"]); src = src if src.is_absolute() else base / src; rows = json.loads((base / brief["letters"]).read_text(encoding="utf-8")); words = json.loads((base / brief["words"]).read_text(encoding="utf-8")) if brief.get("words") else []; words = words["words"] if isinstance(words, dict) else words
    x, _ = read(src); mid = x.mean(1); cuts = [float(c) for c in brief.get("cuts") or []]; out.mkdir(parents=True, exist_ok=True); report = []; takes = []; engine = brief.get("engine") or "auto"
    for e in brief["edits"]:
        for n, ed in enumerate(plan(rows, mid, e, count, cuts), 1):
            y, r = repair(x, [ed], engine); f = out / f"{e['id']}-{n}.wav"; o0 = max(0, int((ed["start"] - 4) * SR)); write(f, y[o0:int((ed["end"] + 4) * SR)]); (out / f"{e['id']}-{n}.toon").write_text(toon().dumps(as_spec(src.resolve(), [ed], engine)), encoding="utf-8"); i = r["edits"][0]
            row = {"id": e["id"], "option": n, "wav": str(f), "wav_starts_at": round(o0 / SR, 3), "span": [ed["start"], ed["end"]], "say": ed["say"], "made_of": ed["made_of"], "cost": ed["cost"], "weakest_join": min(j["same"] for j in i["joins"]), "far_from_source": i["far_from_source"]}; report.append(row)
            if words: w, text, hit = around(words, ed["start"], ed["end"]); takes.append((row, y, w, text, hit))
    if listen and takes:
        import soxr
        import numpy as np
        got = check.listen([(np.pad(soxr.resample(y.mean(1)[int(w[0] * SR):int(w[1] * SR)] * 2, SR, 16000), (0, 4800)).astype("float32"), w[0]) for _, y, w, *_r in takes], lang, pkg=pkg, beam=3)
        for (row, _, _, text, hit), g in zip(takes, got):
            row |= {"heard": " ".join(k[2] for k in g), **judge(text, hit, g)}
        for i in {r["id"] for r in report}:
            best = sorted([r for r in report if r["id"] == i], key=lambda r: (not r["word_right"], len(r["extra"]), -r["right"], -round(r["sure"], 1), r["cost"])); [r.update(rank=k) for k, r in enumerate(best, 1)]
    (out / "report.json").write_text(json.dumps({"source": str(src.resolve()), "options": report}, ensure_ascii=False, indent=1), encoding="utf-8"); return src, report


# ---------------------------------------------------------------- page

TEXT = {"tr": ("Eski", "Seçenek", "önerilen", "Ses düzeltmeleri", "Her yer için eski hâli ve seçenekler. Sesler ölçüldü, kulakla dinlenmedi; beğendiğiniz seçeneğin numarasını yazmanız yeterli.", "saniye"),
        "en": ("Before", "Option", "suggested", "Voice repairs", "The old sound and the options for every place. They were measured, not heard: tell us the number you like.", "second")}


def clip(path, video, a, b, gain, tmp, offset=0.0):
    f = Path(tmp) / "c.mp4"; sound = ["-ss", round(max(0, a - offset), 3), "-t", round(b - a, 3), "-i", path]
    if video: ff("-ss", a, "-t", round(b - a, 3), "-i", video, *sound, "-map", "0:v:0", "-map", "1:a:0", "-vf", "scale=360:-2", "-c:v", "libx264", "-crf", "28", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-af", f"volume={gain}dB", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", f)
    else: f = f.with_suffix(".m4a"); ff(*sound, "-vn", "-af", f"volume={gain}dB", "-c:a", "aac", "-b:a", "128k", f)
    return base64.b64encode(f.read_bytes()).decode()


def page(src, report, out, lang="tr", before=1.2, after=1.0):
    """one page, everything inside it: the old sound next to the options"""
    T = TEXT.get(lang, TEXT["en"]); video = src if src.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm") else None; x, _ = read(src); peak = float(abs(x).max()) or 1; gain = round(min(12, 20 * math.log10(.85 / peak)), 1); cards = ""
    with tempfile.TemporaryDirectory() as tmp:
        def show(path, a, b, offset=0.0):
            d = clip(path, video, a, b, gain, tmp, offset); return f'<video controls playsinline preload="metadata" src="data:video/mp4;base64,{d}#t=0.05"></video>' if video else f'<audio controls src="data:audio/mp4;base64,{d}"></audio>'
        for i in dict.fromkeys(r["id"] for r in report):
            rs = [r for r in report if r["id"] == i]; a, b = max(0, rs[0]["span"][0] - before), rs[0]["span"][1] + after; figs = f"<figure><figcaption>{T[0]}</figcaption>{show(src, a, b)}</figure>"
            for r in rs: figs += f'<figure class="{"y" if r.get("rank") == 1 else ""}"><figcaption>{T[1]} {r["option"]}{" · " + T[2] if r.get("rank") == 1 else ""}</figcaption>{show(r["wav"], a, b, r["wav_starts_at"])}</figure>'
            cards += f'<section><h2>{html.escape(str(rs[0]["say"]))}</h2><p>{str(round(a + before, 1)).replace(".", "," if lang == "tr" else ".")}. {T[5]}</p><div class="c">{figs}</div></section>'
    out.write_text(f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{T[3]}</title><style>
:root{{--bg:#f9fafb;--card:#fff;--line:#e5e7eb;--ink:#111827;--mut:#6b7280}}*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 Geist,"Segoe UI",system-ui,sans-serif}}main{{max-width:1100px;margin:0 auto;padding:36px 16px 60px}}h1{{font-size:26px;margin:0 0 6px}}main>p{{color:var(--mut);margin:0 0 26px;max-width:66ch}}section{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px;margin-bottom:16px}}h2{{font-size:18px;margin:0}}section p{{margin:2px 0 12px;color:var(--mut);font-size:14px}}.c{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}}figure{{margin:0}}figcaption{{font-size:13px;font-weight:600;color:var(--mut);margin-bottom:5px}}.y figcaption{{color:#0054fe}}video{{width:100%;border-radius:8px;background:#000}}audio{{width:100%}}
</style></head><body><main><h1>{T[3]}</h1><p>{T[4]}</p>{cards}</main></body></html>''', encoding="utf-8"); return round(out.stat().st_size / 1e6, 1)


def apply(run, picks, out, base=None, video=None):
    """chosen options in one file; with an approved base only their spans are replaced"""
    rep = json.loads((run / "report.json").read_text(encoding="utf-8")); eds = []; src = Path(rep["source"]); known = {(str(r["id"]), r["option"]) for r in rep["options"]}
    for i, n in picks.items():
        if (i, n) not in known: raise ValueError(f"there is no option {n} for {i}")
        spec = load(run / f"{i}-{n}.toon"); eds += edits(spec)
    x, _ = read(src); y, r = repair(x, sorted(eds, key=lambda e: e["start"]), spec.get("engine") or "auto"); y = patch(read(base)[0], y, [(e["start"] - .02, e["end"] + .02) for e in eds])[0] if base else y; write(out, y); res = {"status": "ok", "wav": str(out), "picks": picks, **r}
    return res | (mux(src, out, video) if video else {})


# ---------------------------------------------------------------- reference

def reference(path, words, out, lo=6, hi=15, skip=(), cuts=()):
    """whole sentences without music, long pauses, doubtful or repaired words; the text goes next to the sound"""
    import numpy as np
    from clean import speech_level
    x, _ = read(path); m = x.mean(1); best = []; starts = [0] + [k + 1 for k, w in enumerate(words[:-1]) if w[2][-1:] in ".!?" or words[k + 1][0] - w[1] > .3]
    for i in starts:
        for j in range(i, len(words)):
            a, b = words[i][0], words[j][1]; n = b - a
            if n > hi: break
            if n < lo or not (words[j][2][-1:] in ".!?" or j == len(words) - 1 or words[j + 1][0] - words[j][1] > .3): continue
            if any(p < b and a < q for p, q in skip) or any(a + .05 < c < b - .05 for c in cuts): continue
            gap = max([words[k + 1][0] - words[k][1] for k in range(i, j)] or [0]); talk, noise = speech_level(m[int(a * SR):int(b * SR)]); p = [w[3] for w in words[i:j + 1]]; best.append((round(3 * min(p) + 4 * sum(p) / len(p) + min(30, talk - noise) / 10 - 2 * max(0, gap - .4) - abs(n - 9) * .08, 2), i, j, round(talk - noise, 1), round(gap, 2)))
    if not best: raise ValueError(f"no whole sentence of {lo}-{hi} s without cuts and repaired words; widen --min/--max")
    s, i, j, snr, gap = max(best); a, b = words[i][0], words[j][1]; c = [t for t in cuts if t >= b - .05]; a0 = max(0, a - .06, *[t for t in cuts if t <= a + .05]); b0 = min(len(m) / SR, b + .12, *(c[:1])); z = m[int(a0 * SR):int(b0 * SR)].copy(); n = int(.012 * SR); z[:n] *= np.linspace(0, 1, n); z[-n:] *= np.linspace(1, 0, n); z = np.r_[z, np.zeros(int(.3 * SR))]
    import soundfile as sf
    sf.write(str(out), z, SR, subtype="PCM_16"); text = " ".join(w[2] for w in words[i:j + 1]); Path(out).with_suffix(".txt").write_text(text + "\n", encoding="utf-8")
    return {"status": "ok", "wav": str(out), "from": round(a0, 2), "to": round(b0, 2), "seconds": round(len(z) / SR, 2), "text": text, "speech_over_noise": snr, "longest_pause": gap, "lowest_confidence": min(w[3] for w in words[i:j + 1]), "others": len(best) - 1, "note": "" if snr >= 20 else "the background is close to the voice: use it only if no quieter recording exists"}


def selftest():
    fails = []; rows = []; t = 0
    for c in "buğünlondakanlıyemek".replace("ğ", "g"): rows.append({"p": c, "s": round(t, 3), "e": round(t + .07, 3), "w": "w", "hz": 200 if CLASS[c] in "VNLB" else 0, "db": -20, "bad": False}); t += .07
    try:
        import numpy as np
        n = np.arange(int((t + .5) * SR)) / SR; mid = sum(np.sin(2 * np.pi * 200 * k * n) / k for k in range(1, 6)) * .05; e = plan(rows, mid, {"id": "a", "start": .5, "end": .75, "say": "ünlü"}, 2)
        if not e or abs(sum(p["length"] for p in e[0]["pieces"]) - .25) > .12: fails.append("plan length")
        s = as_spec("a.wav", e[:1]); back = edits(toon().loads(toon().dumps(s)))
        if [p["from"] for p in back[0]["pieces"]] != [p["from"] for p in e[0]["pieces"]] or not any(p["free"] for p in back[0]["pieces"]): fails.append("spec round trip")
        o = fit(mid, back[0], "own")[0]
        if abs(len(o) / SR - .25) > .01: fails.append(f"edit is {len(o) / SR:.3f} s")
    except ImportError as x: return {"status": "ok", "failures": fails, "skipped": [f"{x.name} not installed"]}
    except RuntimeError as x: return {"status": "ok", "failures": fails, "skipped": [str(x)]}
    w = [[0, 1, "a", 1], [1, 2, "b", 1], [2, 3, "c.", 1], [3.5, 4, "d", 1]]
    if around(w, 1.2, 1.8)[1:] != (["a", "b", "c.", "d"], [1]): fails.append(f"window {around(w, 1.2, 1.8)}")
    if not judge(["a", "b", "c", "d"], [1], [[0, 1, "a", 1], [1, 2, "B.", .8], [2, 3, "c", 1], [3, 4, "dede", 1]])["word_right"] or judge(["a", "b", "c"], [1], [[0, 1, "a", 1], [1, 2, "be", .8], [2, 3, "c", 1]])["word_right"]: fails.append("judge")
    return {"status": "ok" if not fails else "fail", "failures": fails, "skipped": []}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument("--selftest", action="store_true"); ap.add_argument("--json", action="store_true"); sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("setup"); s.add_argument("--write", action="store_true", help="download the missing files (only after a yes)")
    f = sub.add_parser("fix"); f.add_argument("brief", type=Path); f.add_argument("--out", type=Path, required=True); f.add_argument("--options", type=int, default=3); f.add_argument("--listen", action="store_true", help="transcribe every option and rank them"); f.add_argument("--pkg-dir"); f.add_argument("--lang", default="tr"); f.add_argument("--no-page", action="store_true")
    a = sub.add_parser("apply"); a.add_argument("run", type=Path); a.add_argument("--pick", required=True); a.add_argument("--out", type=Path, required=True); a.add_argument("--base"); a.add_argument("--mux")
    r = sub.add_parser("reference"); r.add_argument("audio"); r.add_argument("--words", type=Path, required=True); r.add_argument("--out", type=Path, required=True); r.add_argument("--skip", default=""); r.add_argument("--min", type=float, default=6); r.add_argument("--max", type=float, default=15)
    for p in (s, f, a, r): p.add_argument("--json", action="store_true")
    o = ap.parse_args(argv)
    try:
        if o.selftest: res = selftest()
        elif o.cmd == "setup": res = setup(o.write)
        elif o.cmd == "fix": src, rep = fix(load(o.brief), o.brief.parent, o.out, o.options, o.listen, o.pkg_dir, o.lang); res = {"status": "ok", "options": rep}; res |= {} if o.no_page else {"page": str(o.out / "compare.html"), "page_mb": page(src, rep, o.out / "compare.html", o.lang)}
        elif o.cmd == "apply": res = apply(o.run, {k: int(v) for k, v in (p.split("=") for p in o.pick.split(","))}, o.out, o.base, o.mux)
        elif o.cmd == "reference":
            from clean import scene_cuts
            w = json.loads(o.words.read_text(encoding="utf-8")); res = reference(o.audio, w["words"] if isinstance(w, dict) else w, o.out, o.min, o.max, spans(o.skip), scene_cuts(o.audio) if Path(o.audio).suffix.lower() in (".mp4", ".mov", ".mkv", ".webm") else [])
        else: ap.print_help(); return 2
    except (OSError, ValueError, RuntimeError, ImportError, KeyError, subprocess.CalledProcessError) as e: res = {"status": "error", "error": f"{type(e).__name__}: {e}"}
    print(json.dumps(res, ensure_ascii=False)); return 0 if res["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
