"""Render hero.html frame by frame (Playwright) and encode ../hero.gif + ../hero-poster.png (ffmpeg palettegen/paletteuse).
Usage: python render.py      (needs: pip install playwright imageio-ffmpeg; playwright install chromium)"""
import shutil, subprocess, tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
FPS = 15

def ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()

def main():
    ff = ffmpeg()
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        fr = Path(tmp)
        b = p.chromium.launch()
        pg = b.new_page(viewport={"width": 960, "height": 540})
        pg.goto((HERE / "hero.html").as_uri())
        pg.wait_for_function("window.__ready")
        n = round(pg.evaluate("window.__T") * FPS)
        for i in range(n):
            pg.evaluate(f"window.__seek({i / FPS})")
            pg.screenshot(path=str(fr / f"f{i:04d}.png"))
        b.close()
        pal = fr / "pal.png"
        run = lambda *a: subprocess.run([ff, "-y", "-loglevel", "error", *a], check=True)
        run("-framerate", str(FPS), "-i", str(fr / "f%04d.png"), "-vf", "palettegen=max_colors=96:stats_mode=diff", str(pal))
        run("-framerate", str(FPS), "-i", str(fr / "f%04d.png"), "-i", str(pal),
            "-lavfi", "paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle", "-loop", "0", str(OUT / "hero.gif"))
        shutil.copy(fr / "f0000.png", OUT / "hero-poster.png")
    print(n, "frames ->", OUT / "hero.gif")

if __name__ == "__main__":
    main()
