"""Build deterministic film input for the repository motion-loop renderer.

From the repository root, use a scratch path in place of PROJECT:

    python docs/assets/src/dotagents-film.py PROJECT
    python skills/motion-loop/scripts/motion_render.py PROJECT
    python skills/motion-loop/scripts/motion_check.py PROJECT --frames 10
    python docs/assets/src/dotagents-film-export.py PROJECT --update-readme-assets

The render uses Playwright Chromium. Export uses Pillow and imageio-ffmpeg.
"""
import argparse
import json
from pathlib import Path
from xml.sax.saxutils import escape


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--story", type=Path, default=Path(__file__).with_name("dotagents-story.json"))
    args = parser.parse_args()
    story = json.loads(args.story.read_text(encoding="utf-8-sig"))
    titles = [scene["label"] for scene in story["scenes"]]
    if len(titles) != 5:
        parser.error("the film expects five ordered chapters")
    duration = float(story["durationPerScene"])
    args.project.mkdir(exist_ok=True, parents=True)
    spec = dict(format="square", duration=duration*len(titles), fps=20, style="brand",
                locale="en-US", offline=True, out="dotagents-five-scenes.mp4", crf=17)
    (args.project / "spec.json").write_text(json.dumps(spec, indent=2), encoding="utf-8")
    scenes = []
    for index, title in enumerate(titles):
        start = index * duration
        end = (index + 1) * duration
        scenes.append(
            f'<section class="scene" data-start="{start:.2f}" data-end="{end:.2f}" data-chapter="{index}">'
            f'<canvas width="1080" height="1080" aria-label="{escape(title)}" style="display:block"></canvas>'
            "</section>"
        )
    (args.project / "scenes.html").write_text("\n".join(scenes), encoding="utf-8")
    source = Path(__file__).with_name("dotagents-film.js").read_text(encoding="utf-8")
    (args.project / "extra.js").write_text(
        source.replace("__STORY__", json.dumps(story, ensure_ascii=True)), encoding="utf-8",
    )


if __name__ == "__main__":
    main()
