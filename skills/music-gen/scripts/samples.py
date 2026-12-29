#!/usr/bin/env python3
"""Sampled-instrument pack for music-gen: plan, build, check and credit it.

`references/instruments.toon` names the recordings (pinned by commit) and their licence. Nothing is downloaded
without `build --write`. The pack is shared by every project: `$MUSIC_GEN_HOME` or `~/.cache/music-gen/<pack>`.

Usage:
  samples.py status [--json]                 is the pack here and complete?
  samples.py plan [--json]                   files and size per instrument (reads the public file list only)
  samples.py build --write [--only a,b]      download, trim, tune-check, level and index the pack
  samples.py credits [--json]                licence and credit line per source
  samples.py --selftest [--json]
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import importlib.util
import io
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SR = 48000
ALLOWED = ("CC0-1.0", "CC-BY-3.0", "CC-BY-4.0")
NOTE = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
LAYERS = {"pp": 1, "p": 2, "soft": 2, "mp": 3, "medium": 4, "med": 4, "mf": 4, "f": 6, "loud": 6, "ff": 7, "fff": 8}
SUSTAINED = ("violins", "violas", "cellos", "bass", "flute", "clarinet", "horn")


def _toon():
    for p in (SKILL.parent / "welcome" / "scripts" / "_toon.py", SKILL.parents[1] / "tools" / "_toon.py"):
        if p.is_file():
            spec = importlib.util.spec_from_file_location("_toon", p)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise SystemExit("TOON codec missing: install the sibling `welcome` skill")


def manifest(path=None):
    return _toon().load(Path(path) if path else SKILL / "references" / "instruments.toon")


def home() -> Path:
    return Path(os.environ.get("MUSIC_GEN_HOME") or Path.home() / ".cache" / "music-gen")


def pack_dir(man=None) -> Path:
    return home() / (man or manifest())["pack"]


def check_licences(man) -> list[str]:
    ids = {r["id"] for r in man["repos"]}
    bad = [f"{r['id']}: licence {r['licence']} is not on the allow-list" for r in man["repos"] if r["licence"] not in ALLOWED]
    return bad + [f"{i['id']}: unknown repo {i['repo']}" for i in man["instruments"] if i["repo"] not in ids]


def midi_of(name: str) -> int:
    m = re.fullmatch(r"([A-G])(#?)(-?\d)", name)
    if not m:
        raise ValueError(f"bad note name {name}")
    return 12 * (int(m[3]) + 1) + NOTE[m[1]] + (1 if m[2] else 0)


def layer_of(v) -> int:
    return LAYERS[v] if v in LAYERS else int(v) if v else 4


def tree(repo) -> list[tuple[str, int]]:
    cache = home() / "lists" / f"{repo['id']}-{repo['sha'][:10]}.json"
    if not cache.is_file():
        url = f"https://api.github.com/repos/{repo['repo']}/git/trees/{repo['sha']}?recursive=1"
        req = urllib.request.Request(url, headers={"User-Agent": "music-gen", "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.load(r)
        if data.get("truncated"):
            raise SystemExit(f"file list of {repo['repo']} is truncated")
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps([[t["path"], t.get("size", 0)] for t in data["tree"] if t["type"] == "blob"]), encoding="utf-8")
    return [tuple(x) for x in json.loads(cache.read_text(encoding="utf-8"))]


def select(man, files_by_repo, only=()) -> list[dict]:
    """Every file to fetch: {id, art, repo, path, size, max_s, midi?, layer, piece?}. One file per note + layer."""
    out = []
    for ins in man["instruments"]:
        if only and ins["id"] not in only:
            continue
        rx, seen = re.compile(ins["match"]), set()
        for path, size in files_by_repo[ins["repo"]]:
            folder, _, name = path.rpartition("/")
            if folder != ins["dir"] or not name.lower().endswith((".wav", ".flac")):
                continue
            m = rx.search(name)
            if not m:
                continue
            g = m.groupdict()
            rec = {"id": ins["id"], "art": ins["art"], "repo": ins["repo"], "path": path, "size": size,
                   "max_s": float(ins["max_s"]), "layer": layer_of(g.get("v"))}
            if g.get("n"):
                rec["midi"] = midi_of(g["n"])
                key = (rec["midi"], rec["layer"])
                if key in seen:
                    continue
                seen.add(key)
            else:
                rec["piece"] = g.get("k") or name
            out.append(rec)
    return out


def tune(x, midi_hint):
    """(midi, cents) measured by YIN over the steady part; the octave of the file name is not trusted."""
    import librosa
    import numpy as np
    mono = x.mean(0)
    a = int(.12 * SR); seg = mono[a:a + int(1.2 * SR)]
    if len(seg) < 8192:
        seg = mono[:int(1.2 * SR)]
    if len(seg) < 4096:
        return midi_hint, 0.0, False
    f_hint = 440 * 2 ** ((midi_hint - 69) / 12)
    f0 = librosa.yin(seg.astype("float32"), fmin=max(24, f_hint / 2.4), fmax=min(9000, f_hint * 2.4), sr=SR,
                     frame_length=8192 if f_hint < 300 else 4096)
    m = float(np.median(69 + 12 * np.log2(f0 / 440)))
    near = min((midi_hint - 12, midi_hint, midi_hint + 12), key=lambda k: abs(k - m))
    cents = (m - near) * 100
    return near, cents, abs(cents) <= 32  # more than a third of a semitone is a bad measurement, not a bad instrument


def process(raw: bytes, rec):
    """Trim to the onset, limit the length, level to -20 dBFS (loudest 300 ms), 48 kHz stereo."""
    import numpy as np
    import soundfile as sf
    x, sr = sf.read(io.BytesIO(raw), dtype="float32", always_2d=True)
    x = x.T
    x = np.vstack([x[0], x[0]]) if len(x) == 1 else x[:2]
    if sr != SR:
        import soxr
        x = soxr.resample(x.T, sr, SR).T
    mono = np.abs(x).max(0); peak = float(mono.max()) + 1e-9
    slow = rec["id"] in SUSTAINED and rec["art"] == "sus"
    thr = peak * (.06 if slow else .02)
    swell = rec["art"].startswith("swell") or rec["art"] in ("rise", "roll")
    on = 0 if swell else max(0, int(np.argmax(mono > thr)) - int(.003 * SR))
    x = x[:, on:on + int(rec["max_s"] * SR)]
    n = x.shape[1]; f = min(n, int((.25 if rec["max_s"] > 2 else .06) * SR))
    x = x * np.concatenate([np.ones(n - f), np.cos(np.linspace(0, np.pi / 2, f)) ** 2])
    h = int(.05 * SR); e = np.array([float((x[:, i:i + 6 * h] ** 2).mean()) for i in range(0, max(1, n - 6 * h), h)])
    rms = 10 * np.log10(e.max() + 1e-12)
    return x * 10 ** ((-20 - rms) / 20), rms


def fetch(url: str) -> bytes:
    err = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "music-gen"}), timeout=90) as r:
                return r.read()
        except Exception as e:  # noqa: BLE001 - retried, then reported
            err = e
    raise RuntimeError(f"{url}: {err}")


def build(man, only=(), workers=8, log=None):
    import numpy as np
    import soundfile as sf
    repos = {r["id"]: r for r in man["repos"]}
    recs = select(man, {k: tree(r) for k, r in repos.items()}, only)
    root = pack_dir(man); (root / "audio").mkdir(parents=True, exist_ok=True)
    idx_file = root / "index.json"
    index = json.loads(idx_file.read_text(encoding="utf-8")) if idx_file.is_file() else {}

    def one(rec):
        key = re.sub(r"[^A-Za-z0-9#-]+", "_", f"{rec['repo']}_{rec['path'].rsplit('.', 1)[0]}")[-150:] + ".flac"
        if key in index and (root / "audio" / key).is_file():
            return key, None
        r = repos[rec["repo"]]
        raw = fetch(f"https://raw.githubusercontent.com/{r['repo']}/{r['sha']}/{urllib.parse.quote(rec['path'])}")
        x, rms = process(raw, rec)
        e = {k: rec[k] for k in ("id", "art", "repo", "layer") } | {"rms": round(rms, 1), "len": round(x.shape[1] / SR, 2)}
        if "midi" in rec:
            e["midi"], c, ok = tune(x, rec["midi"])
            e["cents"], e["tuned"] = (round(c, 1) if ok else 0.0), bool(ok)
        else:
            e["piece"] = rec["piece"]
        peak = float(np.abs(x).max())
        g = min(1.0, .98 / peak); e["gain"] = round(1 / g, 4)
        sf.write(root / "audio" / key, (x * g).T, SR, format="FLAC", subtype="PCM_16")
        return key, e

    fails, done = [], 0
    with cf.ThreadPoolExecutor(workers) as ex:
        jobs = {ex.submit(one, r): r for r in recs}
        for j in cf.as_completed(jobs):
            try:
                key, e = j.result()
                if e:
                    index[key] = e
            except Exception as err:  # noqa: BLE001 - one bad file must not lose the rest
                fails.append(f"{jobs[j]['path']}: {err}")
            done += 1
            if log and done % 25 == 0:
                log(f"{done}/{len(recs)}")
                idx_file.write_text(json.dumps(index, indent=0), encoding="utf-8")
    settle_octaves(index)
    idx_file.write_text(json.dumps(index, indent=0), encoding="utf-8")
    return {"status": "ok" if not fails else "warn", "pack": str(root), "files": len(index), "failed": fails[:20],
            "untuned": [k for k, e in index.items() if e.get("tuned") is False][:30]}


def settle_octaves(index):
    """One library names octaves its own way: every note of an articulation gets the offset most notes measured."""
    import collections
    votes = collections.defaultdict(collections.Counter)
    for k, e in index.items():
        if "midi" in e:
            m = re.search(r"_([A-G]#?-?\d)_", "_" + k)
            e["_named"] = midi_of(m[1]) if m else e["midi"]
            if e.get("tuned"):
                votes[e["id"], e["art"]][e["midi"] - e["_named"]] += 1
    for e in index.values():
        if "midi" in e:
            v = votes[e["id"], e["art"]].most_common(1)
            want = e.pop("_named") + (v[0][0] if v else 0)
            if e["midi"] != want:
                e["midi"], e["cents"] = want, 0.0


def status(man):
    root = pack_dir(man); f = root / "index.json"
    if not f.is_file():
        return {"status": "missing", "pack": str(root), "hint": "samples.py plan, then samples.py build --write (ask the user before the download)"}
    index = json.loads(f.read_text(encoding="utf-8"))
    have = {(e["id"], e["art"]) for e in index.values()}
    gone = [f"{i['id']}/{i['art']}" for i in man["instruments"] if (i["id"], i["art"]) not in have]
    lost = [k for k in index if not (root / "audio" / k).is_file()]
    return {"status": "ok" if not gone and not lost else "incomplete", "pack": str(root), "files": len(index),
            "mb": round(sum((root / "audio" / k).stat().st_size for k in index if k not in lost) / 1e6), "missing": gone, "lost": lost[:10]}


def credits(man, used=None):
    return [{"source": r["repo"], "licence": r["licence"], "credit": r["credit"], "credit_required": r["licence"] != "CC0-1.0"}
            for r in man["repos"] if used is None or r["id"] in used]


def selftest():
    fails = []
    man = manifest()
    fails += check_licences(man)
    if not check_licences({"repos": [{"id": "x", "licence": "CC-Sampling-Plus-1.0"}], "instruments": []}):
        fails.append("forbidden licence accepted")
    if (midi_of("A4"), midi_of("C-1"), midi_of("F#3")) != (69, 0, 54):
        fails.append("note names")
    for i in man["instruments"]:
        try:
            re.compile(i["match"])
        except re.error as e:
            fails.append(f"{i['id']}: {e}")
    demo = {"a": [("d/x_C4_v1_rr1.wav", 5), ("d/x_C4_v1_rr2.wav", 5), ("d/x_D4_v3_rr1.wav", 5), ("e/x_D4_v3_rr1.wav", 5)]}
    got = select({"instruments": [{"id": "t", "art": "sus", "repo": "a", "dir": "d", "match": r"^x_(?P<n>[A-G]#?\d)_v(?P<v>\d)", "max_s": 1}]}, demo)
    if [(g["midi"], g["layer"]) for g in got] != [(60, 1), (62, 3)]:
        fails.append("selection")
    return {"status": "ok" if not fails else "fail", "selftest": "samples.py", "failures": fails}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", nargs="?", choices=("status", "plan", "build", "credits"), default="status")
    ap.add_argument("--write", action="store_true"); ap.add_argument("--only", default="")
    ap.add_argument("--json", action="store_true"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    man = manifest(); only = tuple(x for x in a.only.split(",") if x)
    if a.selftest:
        res = selftest()
    elif bad := check_licences(man):
        res = {"status": "error", "errors": bad}
    elif a.command == "status":
        res = status(man)
    elif a.command == "credits":
        res = {"status": "ok", "credits": credits(man)}
    else:
        recs = select(man, {r["id"]: tree(r) for r in man["repos"]}, only)
        rows = {}
        for r in recs:
            q = rows.setdefault(f"{r['id']}/{r['art']}", [0, 0]); q[0] += 1; q[1] += r["size"]
        res = {"status": "ok", "files": len(recs), "download_mb": round(sum(r["size"] for r in recs) / 1e6),
               "empty": [f"{i['id']}/{i['art']}" for i in man["instruments"] if f"{i['id']}/{i['art']}" not in rows and (not only or i['id'] in only)],
               "rows": {k: f"{n} files, {s / 1e6:.0f} MB" for k, (n, s) in rows.items()}}
        if a.command == "build":
            if not a.write:
                res |= {"status": "dry-run", "hint": "add --write to download"}
            else:
                res = build(man, only, log=lambda s: print(s, file=sys.stderr, flush=True))
    print(json.dumps(res, ensure_ascii=False) if a.json else json.dumps(res, ensure_ascii=False, indent=1))
    return 0 if res["status"] in ("ok", "warn", "missing", "incomplete", "dry-run") else 1


if __name__ == "__main__":
    sys.exit(main())
