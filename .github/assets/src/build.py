#!/usr/bin/env python3
"""Render the cutmaster README visuals from the HTML templates in this folder.

Outputs (written to the parent folder, .github/assets/):
  hero.png            timeline.html?mode=hero   (2x, 1920 px wide)
  pipeline.png        pipeline.html
  adjacency.png       adjacency.html
  demo.gif            timeline.html?mode=anim   (frames captured per tick, palette-optimized)

Requirements: Python 3, `pip install playwright`, ffmpeg, Chrome or Chromium
(set CHROME=/path/to/chrome if it is not on PATH), and the Inter font installed.

    python .github/assets/src/build.py            # build everything
    python .github/assets/src/build.py --only png # stills only
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover
    sys.exit("playwright is required: pip install playwright")

SRC = Path(__file__).resolve().parent
ASSETS = SRC.parent

SCALE = 2            # deviceScaleFactor for the PNGs (960 css px -> 1920 px)
GIF_FPS = 15
GIF_SECONDS = 7.0
GIF_WIDTH = 1200

STILLS = {
    "hero.png": "timeline.html?mode=hero",
    "pipeline.png": "pipeline.html",
    "adjacency.png": "adjacency.html",
}


def find_chrome() -> str | None:
    env = os.environ.get("CHROME")
    if env and Path(env).exists():
        return env
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        found = shutil.which(name)
        if found:
            return found
    return None


def launch(p):
    exe = find_chrome()
    kwargs = {"args": ["--no-sandbox", "--force-color-profile=srgb"]}
    if exe:
        kwargs["executable_path"] = exe
    return p.chromium.launch(**kwargs)


def open_page(browser, url: str, scale: float):
    page = browser.new_page(device_scale_factor=scale, viewport={"width": 960, "height": 1500})
    page.goto((SRC / url.split("?")[0]).as_uri() + (("?" + url.split("?", 1)[1]) if "?" in url else ""))
    page.evaluate("document.fonts.ready")
    if not page.evaluate("document.fonts.check('600 20px Inter')"):
        print("warning: Inter is not installed; falling back to the system sans font", file=sys.stderr)
    page.wait_for_function("window.CUTMASTER_READY === true", timeout=10000)
    return page


def build_stills(browser) -> None:
    for name, url in STILLS.items():
        page = open_page(browser, url, SCALE)
        dest = ASSETS / name
        page.locator("#stage").screenshot(path=str(dest))
        page.close()
        print(f"wrote {dest}  {dest.stat().st_size} bytes")


def build_gif(browser) -> None:
    n = int(round(GIF_SECONDS * GIF_FPS))
    tmp = Path(tempfile.mkdtemp(prefix="cutmaster-gif-"))
    try:
        page = open_page(browser, "timeline.html?mode=anim", SCALE)
        stage = page.locator("#stage")
        for i in range(n):
            page.evaluate(f"setT({i / GIF_FPS:.5f})")
            stage.screenshot(path=str(tmp / f"{i:03d}.png"))
        page.close()

        vf = f"scale={GIF_WIDTH}:-1:flags=lanczos"
        palette = tmp / "palette.png"
        base = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-framerate", str(GIF_FPS), "-i", str(tmp / "%03d.png")]
        subprocess.run(base + ["-vf", f"{vf},palettegen=max_colors=256:stats_mode=full", str(palette)], check=True)
        dest = ASSETS / "demo.gif"
        subprocess.run(
            base + ["-i", str(palette), "-lavfi", f"{vf}[x];[x][1:v]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle", "-loop", "0", str(dest)],
            check=True,
        )
        print(f"wrote {dest}  {dest.stat().st_size} bytes")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render the README visuals from the HTML templates.")
    parser.add_argument("--only", choices=["png", "gif", "all"], default="all", help="Build only the stills or only the GIF")
    args = parser.parse_args()
    with sync_playwright() as p:
        browser = launch(p)
        try:
            if args.only in ("png", "all"):
                build_stills(browser)
            if args.only in ("gif", "all"):
                build_gif(browser)
        finally:
            browser.close()


if __name__ == "__main__":
    main()
