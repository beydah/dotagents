"""Encode the approved dotagents film as a GitHub GIF and static poster.

Usage: python dotagents-film-export.py PROJECT
Media is written to PROJECT first. Pass --update-readme-assets to update the README assets.
"""
import argparse
import json
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from imageio_ffmpeg import get_ffmpeg_exe

ROOT = Path(__file__).resolve().parent
OUTCOMES = ("Local memory", "Orchestration", "Planning", "Production", "Tools & tests")
BUDGET = 1_200_000


def ffmpeg(*args):
    subprocess.run([get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", *map(str, args)], check=True)


def font(size, bold=False):
    names = ("arialbd.ttf", "DejaVuSans-Bold.ttf") if bold else ("arial.ttf", "DejaVuSans.ttf")
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def encode_gif(video, directory):
    final = directory / "dotagents-motion.gif"
    graph = (
        "fps={fps},scale={width}:-1:flags=lanczos,split[a][b];"
        "[a]palettegen=max_colors=112:stats_mode=diff[palette];"
        "[b][palette]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
    )
    for width, fps in ((720, 12), (640, 10), (560, 8), (480, 8)):
        ffmpeg("-i", video, "-filter_complex", graph.format(width=width, fps=fps),
               "-loop", 1, final)
        if final.stat().st_size <= BUDGET:
            return final
    raise ValueError(f"GIF exceeds the {BUDGET:,}-byte budget at {width}px")


def proof_frames(video, directory, step):
    frames = []
    for scene in range(5):
        pair = []
        for name, elapsed in (("start", .18), ("outcome", step-.24)):
            target = directory / f"{scene+1:02d}-{name}.png"
            ffmpeg("-ss", f"{scene*step+elapsed:.3f}", "-i", video, "-frames:v", 1, target)
            pair.append(target)
        frames.append(pair)
    return frames


def make_poster(pairs, target):
    size = (960, 844)
    poster = Image.new("RGB", size, "#101812")
    draw = ImageDraw.Draw(poster)
    draw.text((30, 26), "One project. Five scenes.", fill="#eef4ec", font=font(46, bold=True))
    draw.text((32, 94), "dotagents · Bike shop pickup", fill="#afc3af", font=font(28))
    for i, (_, outcome) in enumerate(pairs):
        x = 28 + (i % 2)*456
        y = 151 + (i // 2)*224
        draw.rounded_rectangle((x, y, x+446, y+208), 15, fill="#1d2e24")
        with Image.open(outcome) as frame:
            area = frame.crop((42,249,1038,832)).resize((294,172), Image.Resampling.LANCZOS)
            poster.paste(area, (x+76, y+35))
        draw.text((x+13,y+7), f"{i+1:02d}  {OUTCOMES[i]}", fill="#c7f57b" if i%2==0 else "#d6c7ff",
                  font=font(30, bold=True))
    x, y = 28 + 456, 151 + 2*224
    draw.text((x+23, y+66), "Carry the result", fill="#d6c7ff", font=font(36, bold=True))
    draw.text((x+23, y+115), "into the next session.", fill="#eef4ec", font=font(33))
    poster.save(target, optimize=True)


def make_contact(pairs, target):
    sheet = Image.new("RGB", (1040, 2794), "#121c16")
    draw = ImageDraw.Draw(sheet)
    for i, pair in enumerate(pairs):
        y = i * 558
        draw.text((20, y+12), f"{i+1:02d}  {OUTCOMES[i]} · Start / Outcome", fill="#eef4ec",
                  font=font(26, bold=True))
        for j, frame in enumerate(pair):
            with Image.open(frame) as im:
                sheet.paste(im.convert("RGB").resize((500,500), Image.Resampling.LANCZOS),
                            (16+508*j, y+48))
    sheet.save(target, optimize=True)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("project", type=Path)
    cli.add_argument("--update-readme-assets", action="store_true")
    args = cli.parse_args()
    project = args.project
    spec = json.loads((project/"spec.json").read_text(encoding="utf-8"))
    video = project/spec["out"]
    gif = encode_gif(video, project)
    pairs = proof_frames(video, project, float(spec["duration"])/len(OUTCOMES))
    poster = project/"dotagents-story-poster.png"
    make_poster(pairs, poster)
    make_contact(pairs, project/"scene-comparison.png")
    with Image.open(gif) as img:
        count = img.n_frames
        duration = 0
        for index in range(count):
            img.seek(index)
            duration += img.info.get("duration", 0)
        width, height = img.size
    if not 17_850 <= duration <= 18_150:
        raise ValueError(f"encoded GIF duration differs from 18 s: {duration} ms")
    if args.update_readme_assets:
        for asset in (gif, poster):
            shutil.copyfile(asset, ROOT.parent/asset.name)
    print(json.dumps({"status":"ok","gif":{"w":width,"h":height,"frames":count,"ms":duration,"bytes":gif.stat().st_size},
                      "poster_bytes": poster.stat().st_size,"master_bytes":video.stat().st_size}))


if __name__ == "__main__":
    main()
