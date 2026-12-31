#!/usr/bin/env python3
"""Portrait tools for speaker videos: find the frame where the person looks best, and cut the person out.

  portrait.py status --json                       what is installed, what a setup would download
  portrait.py setup --write --json                download the two models and MediaPipe (ask the user first: about 136 MB)
  portrait.py pick VIDEO --out DIR [--words words.json] [--vf FILTER] [--end S] [--top 8] --json
  portrait.py cutout IMAGE --out person.png [--json]
  portrait.py face IMAGE [--json]                 box of the face (x0, y0, x1, y1), also for a person far away

pick      scores every third frame: eyes open, eyes visible (no glare), smile, calm mouth, sharp, facing the camera, not mid-word.
          Writes frames.png (numbered candidates, best first). Without MediaPipe it falls back to sharpness and silent moments.
cutout    transparent PNG of the person (MODNet, Apache-2.0). Colour of the old background is removed from the soft edge.
Everything runs on this computer. Packages live in ~/.cache/speaker-gen (or $SPEAKER_GEN_CACHE), nothing is installed globally.
The score ranks frames, it does not replace looking at them: open the sheet and choose with your own eyes."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

CACHE = Path(os.environ.get("SPEAKER_GEN_CACHE") or Path.home() / ".cache" / "speaker-gen")
MODELS = {
    "modnet.onnx": dict(url="https://huggingface.co/Xenova/modnet/resolve/main/onnx/model.onnx", mb=25.9, licence="Apache-2.0",
                        sha256="07c308cf0fc7e6e8b2065a12ed7fc07e1de8febb7dc7839d7b7f15dd66584df9"),
    "face_landmarker.task": dict(url="https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
                                 mb=3.8, licence="see the MediaPipe model card", sha256="64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"),
}
PACKAGES = ["mediapipe==1.5.0", "absl-py", "flatbuffers", "opencv-contrib-python"]
WEIGHTS = dict(eyes=26, visible=16, smile=22, calm=12, sharp=10, front=8, silent=6)
FPS = 30


def paths() -> None:
    for p in [CACHE / "py", *filter(None, os.environ.get("SPEAKER_GEN_PY", "").split(os.pathsep))]:
        if str(p) not in sys.path and Path(p).is_dir():
            sys.path.append(str(p))


def has(module: str) -> bool:
    import importlib.util
    paths()
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def status() -> dict:
    need = [n for n in MODELS if not (CACHE / "models" / n).is_file()]
    pk = {m: has(m) for m in ("mediapipe", "cv2", "onnxruntime", "numpy", "PIL", "scipy")}
    return dict(status="ok", cache=str(CACHE), models={n: n not in need for n in MODELS}, packages=pk,
                pick="face scores" if pk["mediapipe"] and "face_landmarker.task" not in need else "fallback: sharpness and silence",
                cutout="modnet" if pk["onnxruntime"] and "modnet.onnx" not in need else "not available: use a design with the full photo",
                setup_downloads=[dict(file=n, source=MODELS[n]["url"], mb=MODELS[n]["mb"], licence=MODELS[n]["licence"]) for n in need]
                + ([] if pk["mediapipe"] else [dict(file="mediapipe 1.5.0 with OpenCV", source="https://pypi.org/project/mediapipe/", mb=95, licence="Apache-2.0")])
                + ([] if pk["onnxruntime"] else [dict(file="onnxruntime", source="https://pypi.org/project/onnxruntime/", mb=14, licence="MIT")]))


def setup(write: bool) -> dict:
    plan = status()
    if not write:
        return dict(plan, status="dry-run", note="add --write after the user agreed to the download")
    (CACHE / "models").mkdir(parents=True, exist_ok=True)
    for name, m in MODELS.items():
        f = CACHE / "models" / name
        if not f.is_file():
            data = urllib.request.urlopen(m["url"], timeout=120).read()
            if hashlib.sha256(data).hexdigest() != m["sha256"]:
                return dict(status="error", error=f"{name}: checksum differs from the pinned one, nothing saved")
            f.write_bytes(data)
    want = ([] if has("mediapipe") else PACKAGES) + ([] if has("onnxruntime") else ["onnxruntime"])
    if want:
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--no-deps", "--target", str(CACHE / "py"), *want], check=True)
    return status()


def ffmpeg() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


# --- best frame -----------------------------------------------------------------------------------------------------------------
def clamp(x: float) -> float:
    return max(0.0, min(1.0, float(x)))


def frame_score(m: dict) -> tuple[float, list[str]]:
    """Points out of 100 from measured parts (each 0..1) and the plain reasons why a frame loses points."""
    why = [w for k, lim, w in (("eyes", .5, "eyes closing"), ("visible", .4, "eyes covered (glare or shadow)"), ("smile", .25, "no smile"),
                               ("calm", .5, "mouth open"), ("sharp", .35, "soft"), ("front", .5, "looking away"), ("silent", .5, "mid-word")) if m[k] < lim]
    s = sum(WEIGHTS[k] * m[k] for k in WEIGHTS)
    if m["eyes"] < .35:
        s *= .45
    return round(s, 1), why


def spread(rows: list[dict], top: int, gap: int = 9) -> list[dict]:
    """Best frames that are at least `gap` frames apart, so the sheet does not show the same moment eight times."""
    out: list[dict] = []
    for r in sorted(rows, key=lambda r: -r["score"]):
        if all(abs(r["frame"] - o["frame"]) >= gap for o in out):
            out.append(r)
        if len(out) == top:
            break
    return out


def in_word(t: float, words: list) -> bool:
    return any(w[0] - .04 <= t <= w[1] + .04 for w in words)


def read_words(path) -> list:
    if not path:
        return []
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(d, dict):                                           # edit_footage.py transcribe: {"segments": [{"words": [...]}]}
        d = d.get("words") or [w for s in d.get("segments", []) for w in s.get("words", [])]
    return [(w["start"], w["end"]) if isinstance(w, dict) else (w[0], w[1]) for w in d]


def pick(video: Path, out: Path, words=None, vf: str = "", end: float | None = None, step: int = 3, top: int = 8, width: int = 540) -> dict:
    import numpy as np
    from PIL import Image, ImageDraw
    paths()
    out.mkdir(parents=True, exist_ok=True)
    f = vf or f"fps={FPS},scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    if vf and f"fps={FPS}" not in vf:
        f = f"fps={FPS}," + vf
    h = width * 16 // 9
    cmd = [ffmpeg(), "-nostdin", "-loglevel", "error", "-i", str(video), *(["-t", str(end)] if end else []), "-vf",
           f"{f},select='not(mod(n\\,{step}))',scale={width}:{h},format=rgb24", "-fps_mode", "vfr", "-f", "rawvideo", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    face, spans = None, read_words(words)
    st = status()
    if st["pick"] == "face scores":
        import mediapipe as mp
        face = landmarker(True)
    rows, thumbs, n, area, tried = [], {}, 0, None, 0

    def detect(a):
        """Landmarks in picture coordinates; a small face is searched again in an enlarged part of the picture."""
        x, y, s, q = 0, 0, 0, a
        if area:
            x, y, s = area
            q = np.asarray(Image.fromarray(a[y:y + s, x:x + s]).resize((640, 640), Image.LANCZOS))
        r = face.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(q)))
        if not r.face_landmarks:
            return None, None
        kx, ky = (s, s) if area else (width, h)
        return r, np.array([(x + p.x * kx, y + p.y * ky) for p in r.face_landmarks[0]])
    while True:
        b = p.stdout.read(width * h * 3)
        if len(b) < width * h * 3:
            break
        a = np.frombuffer(b, np.uint8).reshape(h, width, 3)
        k = n * step
        n += 1
        g = a @ np.array([.299, .587, .114], np.float32)
        row = dict(frame=k, time=round(k / FPS, 2), silent=0.0 if in_word(k / FPS, spans) else 1.0)
        if face:
            r, L = detect(a)
            if r is None and not rows and tried < 2:
                tried, area = tried + 1, find_face_area(a, sees(face))
                r, L = detect(a) if area else (None, None)
            if r is None:
                continue
            c = {x.category_name: x.score for x in r.face_blendshapes[0]}
            x0, y0 = np.maximum(L.min(0), 0).astype(int)
            x1, y1 = np.minimum(L.max(0), (width - 1, h - 1)).astype(int)
            fg = g[y0:y1, x0:x1]
            if fg.size < 500:
                continue
            skin, dark, tint = float(np.median(fg)) + 1, [], []
            for ids in ((33, 133, 159, 145), (362, 263, 386, 374)):
                e = L[list(ids)]
                (ax, ay), (bx, by) = np.floor(e.min(0)).astype(int), np.ceil(e.max(0)).astype(int) + 1
                q = g[max(ay, 0):by, max(ax, 0):bx]
                dark.append(1 - float(np.percentile(q, 25)) / skin if q.size else 0)
                pad = max(2, (by - ay) // 2)                              # lens reflections: green, blue or white spots over the eye
                z = a[max(ay - pad, 0):by + pad, max(ax, 0):bx].astype(np.float32)
                R, G, B = z[..., 0], z[..., 1], z[..., 2]
                tint.append(float(((np.maximum(G, B) > R * 1.12 + 6) & (np.maximum(G, B) > 60) | (z.min(2) > skin * 1.35)).mean()) if z.size else 1)
            M = r.facial_transformation_matrixes[0]
            turn = abs(float(M[0, 2])) + abs(float(M[1, 2])) * .7
            row.update(eyes=clamp(1.25 * (1 - max(c["eyeBlinkLeft"], c["eyeBlinkRight"]))), visible=clamp((min(dark) - .12) / .38), glare=round(max(tint), 3),
                       smile=clamp((c["mouthSmileLeft"] + c["mouthSmileRight"]) / 1.3), calm=clamp(1 - 2.2 * c["jawOpen"] - .8 * c.get("mouthPucker", 0) - .8 * c.get("mouthFunnel", 0)),
                       front=clamp(1.25 - 2.4 * turn), face=[int(x0 * 1080 / width), int(y0 * 1080 / width), int(x1 * 1080 / width), int(y1 * 1080 / width)])
        else:
            fg = g[h // 6:h // 2, width // 5:width * 4 // 5]
            row.update(eyes=1.0, visible=.5, smile=.5, calm=row["silent"], front=.5, glare=0.0, face=None)
        lap = 4 * fg[1:-1, 1:-1] - fg[:-2, 1:-1] - fg[2:, 1:-1] - fg[1:-1, :-2] - fg[1:-1, 2:]
        row["raw_sharp"] = float(lap.var())
        rows.append(row)
        thumbs[k] = a[::2, ::2].copy()
    p.wait()
    if not rows:
        return dict(status="error", error="no frame with a face found" if face else "no frames read")
    hi, lo = np.percentile([r["raw_sharp"] for r in rows], [90, 10])
    base = float(np.percentile([r["glare"] for r in rows], 5))              # glasses that always reflect: judge against this video's cleanest frames
    for r in rows:
        r["visible"] *= clamp(1 - (r["glare"] - base) / .22) * clamp(1.1 - base / .8)
        r["sharp"] = clamp((r.pop("raw_sharp") - lo) / max(hi - lo, 1e-6))
        r["score"], r["why_not"] = frame_score(r)
    best = spread(rows, top)
    W, H = width // 2, h // 2
    sheet = Image.new("RGB", (4 * (W + 6), -(-len(best) // 4) * (H + 6)), "#666")
    for i, r in enumerate(best):
        t = Image.fromarray(thumbs[r["frame"]])
        ImageDraw.Draw(t).text((8, 6), f"{i + 1}. frame {r['frame']}  {r['score']}", fill="#ff0040", stroke_width=2, stroke_fill="white")
        sheet.paste(t, (i % 4 * (W + 6), i // 4 * (H + 6)))
    sheet.save(out / "frames.png")
    num = ("eyes", "visible", "smile", "calm", "sharp", "front", "silent")
    return dict(status="ok", method=st["pick"], scanned=len(rows), sheet=str(out / "frames.png"),
                best=[{k: (round(v, 2) if k in num else v) for k, v in r.items()} for r in best])


# --- light ----
def polish(image: Path, gamma: float = .88, face=None) -> dict:
    """Light for the cover, on the whole picture and the same for everybody: a soft lift, a little contrast, a little sharpness.
    Never aim at a face brightness: that would change the colour of the skin. Coloured screen reflections on glasses become neutral;
    nothing is painted or removed."""
    import numpy as np
    from PIL import Image, ImageFilter
    from scipy.ndimage import label
    im = Image.open(image).convert("RGB")
    a = np.asarray(im, np.float32) / 255
    if face:
        x0, y0, x1, y1 = face
        p = (y1 - y0) // 10
        q = np.s_[max(0, y0 + 2 * p):y0 + 6 * p, max(0, x0 - p):x1 + p]
        z = a[q]
        r, g, b = z[..., 0], z[..., 1], z[..., 2]
        k = np.clip((np.maximum(g, b * .96) - r) / .05, 0, 1) * .92                      # skin is never greener or bluer than it is red
        lb, _ = label(k > .02)                                                           # a reflection lies inside the face; a patch that
        edge = np.unique(np.concatenate([lb[:, 0], lb[:, -1], lb[0], lb[-1]]))           # reaches the edge of the box is a coloured wall
        k = np.where(np.isin(lb, edge[edge > 0]), 0, k)[..., None]
        a = a.copy()
        a[q] = z + ((z @ np.array([.2126, .7152, .0722], np.float32))[..., None] - z) * k
    a = a ** gamma
    a = a + .07 * (a - .5) * (1 - np.abs(2 * a - 1))
    Image.fromarray((a * 255).round().clip(0, 255).astype(np.uint8)).filter(ImageFilter.UnsharpMask(3, 45, 2)).save(image)
    return dict(status="ok", out=str(image), gamma=gamma)


# --- cut-out --------------------------------------------------------------------------------------------------------------------
def matte(im, long_side: int = 1024):
    """Alpha 0..1 of the person in a PIL image."""
    import numpy as np
    import onnxruntime as ort
    from PIL import Image
    global _SESSION
    _SESSION = _SESSION or ort.InferenceSession(str(CACHE / "models/modnet.onnx"), providers=["CPUExecutionProvider"])
    k = long_side / max(im.size)
    size = tuple(max(32, round(v * k / 32) * 32) for v in im.size)
    x = np.asarray(im.resize(size, Image.LANCZOS), np.float32).transpose(2, 0, 1)[None] / 127.5 - 1
    a = _SESSION.run(None, {"input": x})[0][0, 0]
    return np.asarray(Image.fromarray((a * 255).round().clip(0, 255).astype(np.uint8)).resize(im.size, Image.BICUBIC), np.float32) / 255


_SESSION = None


def cutout(image: Path, out: Path) -> dict:
    import numpy as np
    from PIL import Image
    from scipy.ndimage import binary_dilation, binary_fill_holes, gaussian_filter as gf, label
    paths()
    if status()["cutout"] != "modnet":
        return dict(status="error", error="MODNet or onnxruntime is missing: run setup, or use a cover design that shows the full photo")
    im = Image.open(image).convert("RGB")
    a = matte(im)
    lb, n = label(a > .5)
    if not n:
        return dict(status="error", error="no person found")
    body = lb == np.bincount(lb[lb > 0]).argmax()                      # only the largest figure, no islands
    ys, xs = np.nonzero(body)
    y0, w = int(ys.min()), int(xs.max() - xs.min())
    top = xs[ys < y0 + max(60, w // 3)]                                # second pass on the head at full size: finer hair
    c, r = float(np.median(top)), max(200, int(w * .62))
    q = (max(0, int(c - r)), max(0, y0 - r // 4), min(im.width, int(c + r)), min(im.height, y0 + int(r * 1.5)))
    fine = matte(im.crop(q), 1024)
    f = np.ones_like(fine)
    m = max(8, r // 8)
    for ax, (lo, hi) in ((0, (q[1] > 0, q[3] < im.height)), (1, (q[0] > 0, q[2] < im.width))):
        v = np.arange(f.shape[ax], dtype=np.float32)
        ramp = np.minimum(np.clip(v / m, 0, 1) if lo else 1, np.clip((f.shape[ax] - 1 - v) / m, 0, 1) if hi else 1) * np.ones_like(v)
        f *= ramp[:, None] if ax == 0 else ramp[None]
    z = a[q[1]:q[3], q[0]:q[2]]
    a[q[1]:q[3], q[0]:q[2]] = z * (1 - f) + fine * f
    a *= gf(binary_dilation(body, iterations=22).astype(np.float32), 4)
    a = np.clip((a - .06) / .88, 0, 1)
    I = np.asarray(im, np.float32) / 255
    bg = (a < .02).astype(np.float32)
    B = np.stack([gf(I[..., k] * bg, 9) for k in range(3)], 2) / (gf(bg, 9) + 1e-4)[..., None]
    A = a[..., None]                                                   # I = A*F + (1-A)*B: take the old background out of the soft edge
    F = np.where(A > .98, I, np.clip((I - (1 - A) * B) / np.maximum(A, .12), 0, 1))
    k2 = a ** 3
    S = np.stack([gf(F[..., k] * k2, 3) for k in range(3)], 2) / (gf(k2, 3) + 1e-5)[..., None]
    t = np.clip((A - .15) / .45, 0, 1)
    F = np.where(A > .98, I, F * t + np.clip(S, 0, 1) * (1 - t))
    out.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray((np.dstack([F, a]) * 255).round().clip(0, 255).astype(np.uint8), "RGBA").save(out)
    soft = float(((a > .1) & (a < .9)).sum() / max(1, body.sum()))
    holes = float((binary_fill_holes(body) & ~body).sum() / max(1, body.sum()))
    warn = [w for w, x in (("wide soft edge: look at the hair at 2x", soft > .09), ("holes inside the figure, probably an object in the hand: use a design with the full photo", holes > .009)) if x]
    return dict(status="ok", out=str(out), box=[int(xs.min()), y0, int(xs.max()) + 1, int(ys.max()) + 1], size=list(im.size),
                soft_edge=round(soft, 3), holes=round(holes, 4), warnings=warn)


def tiles(w: int, h: int) -> list[tuple[int, int, int]]:
    """Overlapping squares (x, y, side) that cover the picture in two sizes: the search grid for a small face."""
    out = []
    for k in (.55, .34):
        s = int(w * k)
        nx, ny = max(2, round((w - s) / (s * .5)) + 1), max(2, round((h - s) / (s * .5)) + 1)
        out += [(int((w - s) * i / (nx - 1)), int((h - s) * j / (ny - 1)), s) for j in range(ny) for i in range(nx)]
    return out


def find_face_area(a, sees):
    """Part of the picture around a small face: (x, y, side) or None. `sees(crop)` returns the face box inside a 640 px crop or None."""
    import numpy as np
    from PIL import Image
    im = Image.fromarray(a)
    h, w = a.shape[:2]
    for x, y, s in tiles(w, h):
        b = sees(np.ascontiguousarray(np.asarray(im.crop((x, y, x + s, y + s)).resize((640, 640), Image.LANCZOS))))
        if b:
            k = s / 640
            cx, cy, f = x + (b[0] + b[2]) / 2 * k, y + (b[1] + b[3]) / 2 * k, (b[3] - b[1]) * k
            n = int(min(max(f * 3.2, 60), w, h))
            return int(np.clip(cx - n / 2, 0, w - n)), int(np.clip(cy - n / 2, 0, h - n)), n
    return None


def landmarker(blend: bool = False):
    from mediapipe.tasks import python as mpt
    from mediapipe.tasks.python import vision
    return vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
        base_options=mpt.BaseOptions(model_asset_buffer=(CACHE / "models/face_landmarker.task").read_bytes()),
        output_face_blendshapes=blend, output_facial_transformation_matrixes=blend, num_faces=1))


def sees(lm):
    """Function for find_face_area: face box in a 640 px crop."""
    import mediapipe as mp

    def f(q):
        r = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=q))
        if not r.face_landmarks:
            return None
        xs, ys = [p.x * 640 for p in r.face_landmarks[0]], [p.y * 640 for p in r.face_landmarks[0]]
        return min(xs), min(ys), max(xs), max(ys)
    return f


def face_box(image: Path) -> dict:
    import numpy as np
    from PIL import Image
    paths()
    if status()["pick"] != "face scores":
        return dict(status="error", error="MediaPipe is missing: run setup, or write the face box by hand")
    import mediapipe as mp
    lm = landmarker()
    im = Image.open(image)
    if im.mode == "RGBA":
        im = Image.alpha_composite(Image.new("RGBA", im.size, "#c8c4bc"), im)
    im = im.convert("RGB")
    a = np.asarray(im)
    for step in (0, 1):
        x, y, s = 0, 0, 0
        q = im
        if step:
            area = find_face_area(a, sees(lm))
            if not area:
                break
            x, y, s = area
            q = im.crop((x, y, x + s, y + s)).resize((768, 768), Image.LANCZOS)
        r = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(np.asarray(q))))
        if r.face_landmarks:
            kx, ky = (s, s) if step else im.size
            xs, ys = [x + p.x * kx for p in r.face_landmarks[0]], [y + p.y * ky for p in r.face_landmarks[0]]
            return dict(status="ok", face=[round(min(xs)), round(min(ys)), round(max(xs)), round(max(ys))], size=list(im.size))
    return dict(status="error", error="no face found")


def selftest() -> dict:
    good = dict(eyes=1, visible=1, smile=1, calm=1, sharp=1, front=1, silent=1)
    a, b, c = frame_score(good), frame_score(dict(good, eyes=.1)), frame_score(dict(good, silent=0, calm=.2))
    rows = [dict(frame=i, score=100 - abs(i - 50)) for i in range(0, 100, 3)]
    s = spread(rows, 4)
    ok = a == (100.0, []) and b[0] < 40 and "eyes closing" in b[1] and "mid-word" in c[1] and sum(WEIGHTS.values()) == 100 \
        and all(abs(x["frame"] - y["frame"]) >= 9 for x in s for y in s if x is not y) and in_word(1.0, [(.9, 1.1)]) and not in_word(2, [(.9, 1.1)])
    return dict(status="ok" if ok else "error", checks=6)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--json", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    for name in ("status", "setup", "pick", "cutout", "face"):
        s = sub.add_parser(name)
        s.add_argument("--json", action="store_true")
        if name == "setup":
            s.add_argument("--write", action="store_true")
        if name == "face":
            s.add_argument("input", type=Path)
        if name in ("pick", "cutout"):
            s.add_argument("input", type=Path)
            s.add_argument("--out", type=Path, required=True)
        if name == "pick":
            s.add_argument("--words")
            s.add_argument("--vf", default="")
            s.add_argument("--end", type=float)
            s.add_argument("--top", type=int, default=8)
            s.add_argument("--step", type=int, default=3)
    a = ap.parse_args(argv)
    if a.selftest:
        r = selftest()
    elif a.cmd == "setup":
        r = setup(a.write)
    elif a.cmd == "pick":
        r = pick(a.input, a.out, a.words, a.vf, a.end, a.step, a.top)
    elif a.cmd == "cutout":
        r = cutout(a.input, a.out)
    elif a.cmd == "face":
        r = face_box(a.input)
    else:
        r = status()
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["status"] in ("ok", "dry-run") else 1


if __name__ == "__main__":
    sys.exit(main())
