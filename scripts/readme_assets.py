#!/usr/bin/env python3
"""Build the synthetic README images for cutmaster.

Renders four assets into <repo>/assets/:
  timeline-hero.png, pipeline.png, adjacency.png, timeline-loop.gif

No episode footage and no personal content. Rebuild with:

    python scripts/readme_assets.py
"""

from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"

BG = (13, 14, 16)
PANEL = (22, 23, 27)
PANEL2 = (28, 30, 36)
EDGE = (48, 50, 58)
TEXT = (236, 234, 228)
MUTED = (148, 150, 158)
DIM = (98, 100, 108)
AMBER = (245, 186, 64)
PLAYHEAD = (232, 78, 70)
WAVE = (110, 204, 168)
FRONT = (72, 118, 198)
SIDE = (86, 168, 196)
TIGHT = (118, 96, 196)
GRAPHIC = (210, 148, 62)
GRAPHIC2 = (196, 118, 78)
OK = (88, 196, 132)
BAD = (232, 78, 70)
LINE = (38, 40, 46)
CHIP_BG = (36, 38, 46)

DURATION = 48.0

CLIPS = [
    (0.0, 8.0, FRONT, "HOST  FRONT", "wide"),
    (8.0, 16.0, SIDE, "HOST  SIDE", "wide"),
    (16.0, 26.0, GRAPHIC, "GRAPHIC  01", "illustration"),
    (26.0, 30.0, TIGHT, "FRONT", "tight"),
    (30.0, 40.0, GRAPHIC2, "GRAPHIC  02", "illustration"),
    (40.0, 48.0, FRONT, "HOST  FRONT", "wide  ·  sign-off"),
]

# Short, generic cues that fit the shortest blocks at 1920px.
CAPTIONS = [
    (0.0, 7.6, "Story first."),
    (8.2, 15.4, "Cut on the breath."),
    (16.4, 25.0, "Hold the frame."),
    (26.2, 29.5, "Now."),
    (30.4, 39.0, "Say it plainly."),
    (40.2, 48.0, "And cut."),
]

CUTS = [8.0, 16.0, 26.0, 30.0, 40.0]


def _first_file(candidates: list[Path]) -> Path | None:
    for path in candidates:
        if path.is_file():
            return path
    return None


def _google_dir() -> Path:
    return Path("/usr/share/fonts/truetype/sand-box/google")


def load_font(style: str, size: int) -> ImageFont.FreeTypeFont:
    """Load a UI font. Prefers Barlow / IBM Plex Mono, then Liberation / DejaVu."""
    g = _google_dir()
    families = {
        "sans-bold": [
            g / "Barlow/Barlow-Bold.ttf",
            Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ],
        "sans-semibold": [
            g / "Barlow/Barlow-SemiBold.ttf",
            g / "Barlow/Barlow-Bold.ttf",
            Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ],
        "sans": [
            g / "Barlow/Barlow-Regular.ttf",
            Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ],
        "mono-bold": [
            g / "IBM Plex Mono/IBMPlexMono-SemiBold.ttf",
            g / "IBM Plex Mono/IBMPlexMono-Bold.ttf",
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"),
        ],
        "mono-medium": [
            g / "IBM Plex Mono/IBMPlexMono-Medium.ttf",
            g / "IBM Plex Mono/IBMPlexMono-SemiBold.ttf",
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"),
        ],
        "mono": [
            g / "IBM Plex Mono/IBMPlexMono-Regular.ttf",
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"),
        ],
    }
    path = _first_file(families[style])
    if path is None:
        return ImageFont.load_default()
    return ImageFont.truetype(str(path), size)


def rr(draw: ImageDraw.ImageDraw, box, radius, fill, outline=None, width=1) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def measure(font: ImageFont.ImageFont, text: str) -> tuple[int, int]:
    bbox = font.getbbox(text)
    return bbox[2] - bbox[0], bbox[3] - bbox[1]


def text_width(font: ImageFont.ImageFont, text: str) -> int:
    return int(font.getlength(text))


def fit_text(text: str, font: ImageFont.ImageFont, max_w: int) -> str:
    """Return text, with a trailing ellipsis if it cannot fit. Prefer not to use this."""
    if text_width(font, text) <= max_w:
        return text
    ell = "…"
    for i in range(len(text), 0, -1):
        candidate = text[:i].rstrip(" .,") + ell
        if text_width(font, candidate) <= max_w:
            return candidate
    return ell


def blend(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def speech_envelope(n: int, duration: float = DURATION) -> list[float]:
    phrases = [
        (0.3, 7.6, 0.85),
        (8.2, 15.4, 0.80),
        (16.2, 25.2, 0.55),
        (26.2, 29.5, 0.75),
        (30.3, 39.2, 0.50),
        (40.2, 47.2, 0.90),
    ]
    out: list[float] = []
    for i in range(n):
        t = i / max(n - 1, 1) * duration
        amp = 0.12
        for start, end, peak in phrases:
            if start <= t <= end:
                u = (t - start) / (end - start)
                env = math.sin(math.pi * u) ** 0.7
                syll = 0.55 + 0.45 * abs(math.sin(t * 7.3 + start))
                syll *= 0.7 + 0.3 * abs(math.sin(t * 13.1))
                amp = peak * env * syll
                break
        amp *= 0.92 + 0.08 * math.sin(i * 1.7)
        out.append(max(0.04, min(1.0, amp)))
    return out


def draw_waveform(draw: ImageDraw.ImageDraw, box, envelope, color=WAVE, until: float | None = None) -> None:
    x0, y0, x1, y1 = box
    mid = (y0 + y1) / 2
    h = (y1 - y0) / 2 - 2
    width = x1 - x0
    n = len(envelope)
    draw.line((x0, mid, x1, mid), fill=(60, 70, 66), width=1)
    limit = n if until is None else max(1, int(until * (n - 1)))
    dim = blend(color, PANEL2, 0.55)
    for i, amp in enumerate(envelope):
        x = x0 + int(i * width / max(n - 1, 1))
        a = int(h * amp)
        fill = color if i <= limit else dim
        draw.line((x, mid - a, x, mid + a), fill=fill, width=2)


def chip(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    label: str,
    font: ImageFont.ImageFont,
    fill,
    fg=BG,
    pad_x: int = 14,
    pad_y: int = 8,
    radius: int = 10,
    alpha: float = 1.0,
) -> int:
    if alpha < 1.0:
        fill = blend(BG, fill if isinstance(fill, tuple) and len(fill) == 3 else CHIP_BG, alpha)
        fg = blend(BG, fg, alpha)
    w = text_width(font, label)
    h = measure(font, label)[1]
    box_h = h + pad_y * 2
    box = (x, y, x + w + pad_x * 2, y + box_h)
    rr(draw, box, radius, fill=fill)
    # Vertically center with an alphabetic-aware anchor.
    cx = x + pad_x + w / 2
    cy = y + box_h / 2
    draw.text((cx, cy), label, font=font, fill=fg, anchor="mm")
    return int(box[2])


def draw_timeline(
    width: int = 1920,
    height: int = 1000,
    *,
    playhead_t: float = 22.0,
    cut_flash: float = 0.0,
    chip_progress: float = 1.0,
    title: str = "Narration is the clock. Visuals follow.",
    subtitle: tuple[str, ...] = (
        "A long-form YouTube edit: voiceover as the master track,",
        "presenter coverage that never jump-cuts, graphics on the beat, then a checked delivery.",
    ),
    reveal_captions: bool = False,
) -> Image.Image:
    img = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(img)

    brand_f = load_font("sans-semibold", 24)
    title_f = load_font("sans-bold", 56)
    sub_f = load_font("sans", 26)
    label_f = load_font("mono-medium", 16)
    label_sm = load_font("mono", 14)
    tick_f = load_font("mono", 14)
    block_f = load_font("mono-bold", 16)
    block_sub = load_font("mono", 13)
    chip_f = load_font("mono-medium", 15)
    cue_f = load_font("mono", 14)

    # Header
    d.text((72, 40), "CUTMASTER", font=brand_f, fill=AMBER)
    d.text((72, 82), title, font=title_f, fill=TEXT)
    yy = 156
    for line in subtitle:
        d.text((72, yy), line, font=sub_f, fill=MUTED)
        yy += 34

    # Panel
    px0, py0, px1, py1 = 72, 240, width - 72, height - 96
    rr(d, (px0, py0, px1, py1), 20, fill=PANEL, outline=EDGE, width=1)

    left_gutter = 200
    track_x0 = px0 + left_gutter
    track_x1 = px1 - 40
    track_w = track_x1 - track_x0

    def tx(t: float) -> int:
        return int(track_x0 + (max(0.0, min(DURATION, t)) / DURATION) * track_w)

    # Ruler
    ruler_y = py0 + 20
    d.text((px0 + 28, ruler_y + 14), "TIME", font=label_f, fill=DIM)
    for t in range(0, 49, 4):
        x = tx(float(t))
        d.line((x, ruler_y + 8, x, ruler_y + 20), fill=EDGE, width=1)
        label = f"{t:02d}s"
        # Keep the last tick inside the panel.
        anchor = "lt" if t < DURATION else "rt"
        lx = x + 4 if t < DURATION else x
        d.text((lx, ruler_y + 22), label, font=tick_f, fill=DIM, anchor=anchor)
    d.line((track_x0, ruler_y + 46, track_x1, ruler_y + 46), fill=LINE, width=1)

    # Video track
    vid_y = py0 + 84
    vid_h = 128
    d.text((px0 + 28, vid_y + 16), "V1  VIDEO", font=label_f, fill=MUTED)
    d.text((px0 + 28, vid_y + 40), "presenter +", font=label_sm, fill=DIM)
    d.text((px0 + 28, vid_y + 60), "graphics", font=label_sm, fill=DIM)

    gap = 4
    active_clip = None
    for start, end, color, name, framing in CLIPS:
        if start <= playhead_t < end or (end == DURATION and playhead_t >= start):
            active_clip = start
        x0 = tx(start) + (gap if start else 0)
        x1 = tx(end) - gap
        fill = color
        if active_clip == start:
            fill = blend(color, (255, 255, 255), 0.10)
        rr(d, (x0, vid_y, x1, vid_y + vid_h), 9, fill=fill)
        inner = x1 - x0 - 24
        name_drawn = name if text_width(block_f, name) <= inner else fit_text(name, block_f, inner)
        framing_drawn = framing if text_width(block_sub, framing) <= inner else fit_text(framing, block_sub, inner)
        time_label = f"{start:.0f}–{end:.0f}s"
        d.text((x0 + 14, vid_y + 26), name_drawn, font=block_f, fill=(255, 255, 255))
        d.text((x0 + 14, vid_y + 52), framing_drawn, font=block_sub, fill=(240, 240, 245))
        if text_width(block_sub, time_label) <= inner:
            d.text((x0 + 14, vid_y + 92), time_label, font=block_sub, fill=(235, 235, 240))

    # Audio track
    aud_y = vid_y + vid_h + 30
    aud_h = 100
    d.text((px0 + 28, aud_y + 18), "A1  VO", font=label_f, fill=MUTED)
    d.text((px0 + 28, aud_y + 42), "master track", font=label_sm, fill=DIM)
    d.text((px0 + 28, aud_y + 62), "uncut", font=label_sm, fill=OK)
    rr(d, (track_x0, aud_y, track_x1, aud_y + aud_h), 9, fill=PANEL2)
    env = speech_envelope(max(200, int(track_w / 2)))
    draw_waveform(
        d,
        (track_x0 + 4, aud_y + 10, track_x1 - 4, aud_y + aud_h - 10),
        env,
        color=WAVE,
        until=playhead_t / DURATION,
    )

    # Caption track
    srt_y = aud_y + aud_h + 26
    srt_h = 68
    d.text((px0 + 28, srt_y + 12), "SRT", font=label_f, fill=MUTED)
    d.text((px0 + 28, srt_y + 36), "captions", font=label_sm, fill=DIM)
    for start, end, text in CAPTIONS:
        x0, x1 = tx(start) + 3, tx(end) - 3
        active = start <= playhead_t <= end or (end == DURATION and playhead_t >= start)
        upcoming = playhead_t < start
        if upcoming:
            fill, fg, outline = (32, 34, 40), DIM, EDGE
        elif active:
            fill, fg, outline = (48, 52, 64), TEXT, AMBER
        else:
            fill, fg, outline = (36, 38, 46), TEXT, EDGE
        rr(d, (x0, srt_y, x1, srt_y + srt_h), 8, fill=fill, outline=outline, width=1)
        # In the loop GIF, captions appear as the playhead reaches them.
        # The still hero shows the finished timeline, so every cue is visible.
        show = True
        fade = 1.0
        if reveal_captions:
            if playhead_t < start:
                show = False
            elif playhead_t < start + 0.7:
                fade = (playhead_t - start) / 0.7
        if show:
            inner = x1 - x0 - 16
            drawn = text if text_width(cue_f, text) <= inner else fit_text(text, cue_f, inner)
            color = blend(fill, fg, fade)
            d.text((x0 + (x1 - x0) / 2, srt_y + srt_h / 2), drawn, font=cue_f, fill=color, anchor="mm")

    # Cut flash
    if cut_flash > 0:
        # Find nearest cut to the playhead.
        nearest = min(CUTS, key=lambda c: abs(c - playhead_t))
        if abs(nearest - playhead_t) < 0.8:
            cx = tx(nearest)
            color = blend(PANEL, AMBER, cut_flash)
            d.line((cx, vid_y - 6, cx, srt_y + srt_h + 4), fill=color, width=3)

    # Playhead
    ph = tx(playhead_t)
    d.line((ph, ruler_y + 6, ph, srt_y + srt_h + 8), fill=PLAYHEAD, width=2)
    d.polygon(
        [(ph - 8, ruler_y + 2), (ph + 8, ruler_y + 2), (ph, ruler_y + 16)],
        fill=PLAYHEAD,
    )

    # Footer chips. chip_progress 0..1 reveals them in order.
    chips = [
        (AMBER, BG, "1920×1080  ·  24 fps"),
        (OK, BG, "−14 LUFS  ·  TP −1 dBTP"),
        (FRONT, (255, 255, 255), "adjacency  OK"),
        (CHIP_BG, TEXT, "QC  passed"),
        (CHIP_BG, TEXT, "master  ·  proxy  ·  upload  ·  .srt"),
    ]
    fy = height - 70
    x = 72
    n = len(chips)
    for i, (bgc, fgc, lab) in enumerate(chips):
        appear = (chip_progress * n) - i
        if appear <= 0:
            # ghost
            x = chip(d, x, fy, lab, chip_f, CHIP_BG, fg=DIM, alpha=0.45) + 14
        else:
            x = chip(d, x, fy, lab, chip_f, bgc, fg=fgc, alpha=min(1.0, appear)) + 14

    return img


def arrow_h(draw: ImageDraw.ImageDraw, x0: float, y: float, x1: float, color=MUTED) -> None:
    draw.line((x0, y, x1 - 9, y), fill=color, width=2)
    draw.polygon([(x1, y), (x1 - 10, y - 5), (x1 - 10, y + 5)], fill=color)


def arrow_v(draw: ImageDraw.ImageDraw, x: float, y0: float, y1: float, color=MUTED) -> None:
    draw.line((x, y0, x, y1 - 9), fill=color, width=2)
    draw.polygon([(x, y1), (x - 6, y1 - 10), (x + 6, y1 - 10)], fill=color)


def draw_pipeline(width: int = 1920, height: int = 860) -> Image.Image:
    img = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(img)

    brand_f = load_font("sans-semibold", 24)
    title_f = load_font("sans-bold", 48)
    sub_f = load_font("sans", 26)
    node_t = load_font("sans-semibold", 24)
    node_s = load_font("mono", 15)
    io_t = load_font("mono-medium", 16)
    io_s = load_font("mono", 14)
    section = load_font("mono-medium", 15)
    chip_f = load_font("mono-medium", 15)

    d.text((72, 32), "CUTMASTER", font=brand_f, fill=AMBER)
    d.text((72, 70), "From a voiceover to a checked episode.", font=title_f, fill=TEXT)
    d.text(
        (72, 132),
        "The narration is never cut. Everything else is placed, checked, and encoded around it.",
        font=sub_f,
        fill=MUTED,
    )

    mid_x = width // 2

    # IN
    d.text((72, 196), "IN", font=section, fill=DIM)
    inputs = [
        ("SCRIPT", "plain text"),
        ("NARRATION", "master audio  ·  uncut"),
        ("PRESENTER", "front / side / tight"),
        ("GRAPHICS", "or B-roll"),
    ]
    iw, ih, ig = 360, 76, 24
    total = 4 * iw + 3 * ig
    start = (width - total) // 2
    iy = 228
    for i, (name, hint) in enumerate(inputs):
        x = start + i * (iw + ig)
        rr(d, (x, iy, x + iw, iy + ih), 12, fill=PANEL, outline=EDGE, width=1)
        d.text((x + 20, iy + 16), name, font=io_t, fill=TEXT)
        d.text((x + 20, iy + 42), hint, font=io_s, fill=MUTED)

    arrow_v(d, mid_x, iy + ih + 6, iy + ih + 36)

    # PROCESS
    d.text((72, 352), "PROCESS", font=section, fill=DIM)
    stages = [
        ("Align", "Whisper word times\nsnapped to speech", WAVE),
        ("EDL", "Beats + coverage\nadjacency rule", FRONT),
        ("Render", "1920×1080 segments\nFFmpeg concat", TIGHT),
        ("Loudnorm", "−14 LUFS  ·  −1 dBTP\nsecond measure", AMBER),
        ("QC", "freeze  ·  black\nduration  ·  peaks", OK),
    ]
    nw, nh, ng = 296, 132, 24
    stotal = 5 * nw + 4 * ng
    sx0 = (width - stotal) // 2
    ny = 384
    for i, (name, hint, accent) in enumerate(stages):
        x = sx0 + i * (nw + ng)
        rr(d, (x, ny, x + nw, ny + nh), 16, fill=PANEL2, outline=EDGE, width=1)
        d.rounded_rectangle((x, ny, x + nw, ny + 8), radius=16, fill=accent)
        d.rectangle((x, ny + 4, x + nw, ny + 8), fill=accent)
        d.text((x + nw / 2, ny + 36), name, font=node_t, fill=TEXT, anchor="mt")
        yy = ny + 70
        for line in hint.split("\n"):
            d.text((x + nw / 2, yy), line, font=node_s, fill=MUTED, anchor="mt")
            yy += 22
        if i < len(stages) - 1:
            arrow_h(d, x + nw, ny + nh / 2, x + nw + ng)

    arrow_v(d, mid_x, ny + nh + 6, ny + nh + 36)

    # OUT
    d.text((72, 580), "OUT", font=section, fill=DIM)
    outputs = [
        ("episode_master.mp4", "crf 18  ·  +faststart", AMBER),
        ("episode_proxy.mp4", "720p  ·  crf 26  ·  review", FRONT),
        ("episode_upload.mp4", "crf 19  ·  maxrate 8M", TIGHT),
        ("episode.srt", "from the alignment", WAVE),
        ("qc_report.json", "freezedetect  ·  loudness", OK),
    ]
    ow, oh, og = 328, 92, 20
    ototal = 5 * ow + 4 * og
    ox0 = (width - ototal) // 2
    oy = 612
    for i, (name, hint, accent) in enumerate(outputs):
        x = ox0 + i * (ow + og)
        rr(d, (x, oy, x + ow, oy + oh), 12, fill=PANEL, outline=EDGE, width=1)
        d.rectangle((x, oy, x + 7, oy + oh), fill=accent)
        d.text((x + 24, oy + 22), name, font=io_t, fill=TEXT)
        d.text((x + 24, oy + 50), hint, font=io_s, fill=MUTED)

    fy = height - 60
    x = 72
    for lab in (
        "story is king",
        "audio leads, visuals follow",
        "invisible cuts",
        "verify before presenting",
    ):
        x = chip(d, x, fy, lab, chip_f, CHIP_BG, fg=TEXT) + 14

    return img


def _shot_block(draw, box, color, line1, line2, line3, fonts) -> None:
    x0, y0, x1, y1 = box
    rr(draw, box, 12, fill=color)
    inner = x1 - x0 - 28
    f1, f2, f3 = fonts
    draw.text((x0 + 18, y0 + 24), fit_text(line1, f1, inner), font=f1, fill=(255, 255, 255))
    draw.text((x0 + 18, y0 + 58), fit_text(line2, f2, inner), font=f2, fill=(240, 240, 245))
    if line3:
        draw.text((x0 + 18, y1 - 36), fit_text(line3, f3, inner), font=f3, fill=(235, 235, 240))


def _badge(draw, cx, cy, kind: str, font) -> None:
    if kind == "bad":
        r = 22
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=BAD)
        # X
        s = 9
        draw.line((cx - s, cy - s, cx + s, cy + s), fill=(255, 255, 255), width=3)
        draw.line((cx + s, cy - s, cx - s, cy + s), fill=(255, 255, 255), width=3)
    else:
        r = 22
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=OK)
        # check
        draw.line((cx - 8, cy + 1, cx - 2, cy + 8), fill=(255, 255, 255), width=3)
        draw.line((cx - 2, cy + 8, cx + 9, cy - 7), fill=(255, 255, 255), width=3)


def draw_adjacency(width: int = 1920, height: int = 820) -> Image.Image:
    img = Image.new("RGB", (width, height), BG)
    d = ImageDraw.Draw(img)

    brand_f = load_font("sans-semibold", 24)
    title_f = load_font("sans-bold", 48)
    sub_f = load_font("sans", 26)
    head_f = load_font("sans-semibold", 28)
    body_f = load_font("sans", 22)
    mono_m = load_font("mono-medium", 16)
    mono = load_font("mono", 15)
    block_f = load_font("mono-bold", 22)
    block_sub = load_font("mono", 16)
    rule_f = load_font("mono", 16)

    d.text((72, 32), "CUTMASTER", font=brand_f, fill=AMBER)
    d.text((72, 70), "Family or framing has to change.", font=title_f, fill=TEXT)
    d.text(
        (72, 132),
        "No two consecutive presenter shots may share both camera family and framing.",
        font=sub_f,
        fill=MUTED,
    )

    gap = 36
    mx = 72
    panel_w = (width - mx * 2 - gap) // 2
    py0, py1 = 210, height - 80

    panels = [
        {
            "title": "Jump cut",
            "kicker": "same family  ·  same framing",
            "accent": BAD,
            "shots": [
                (FRONT, "HOST  FRONT", "wide", "front  ×  wide"),
                (FRONT, "HOST  FRONT", "wide", "front  ×  wide"),
            ],
            "verdict": "The cut jumps.",
            "kind": "bad",
        },
        {
            "title": "Invisible cut",
            "kicker": "family or framing changes",
            "accent": OK,
            "shots": [
                (FRONT, "HOST  FRONT", "wide", "front  ×  wide"),
                (SIDE, "HOST  SIDE", "wide", "side  ×  wide"),
                (TIGHT, "HOST  FRONT", "tight", "front  ×  tight"),
            ],
            "verdict": "The cut disappears.",
            "kind": "good",
        },
    ]

    fonts = (block_f, block_sub, mono)

    for i, panel in enumerate(panels):
        x0 = mx + i * (panel_w + gap)
        x1 = x0 + panel_w
        rr(d, (x0, py0, x1, py1), 20, fill=PANEL, outline=EDGE, width=1)
        # accent bar
        d.rounded_rectangle((x0, py0, x1, py0 + 8), radius=20, fill=panel["accent"])
        d.rectangle((x0, py0 + 4, x1, py0 + 8), fill=panel["accent"])

        d.text((x0 + 36, py0 + 32), panel["title"], font=head_f, fill=TEXT)
        d.text((x0 + 36, py0 + 76), panel["kicker"], font=mono_m, fill=MUTED)

        shots = panel["shots"]
        # Leave room for join badges between blocks.
        inner_x0 = x0 + 36
        inner_x1 = x1 - 36
        inner_w = inner_x1 - inner_x0
        join_w = 52
        n = len(shots)
        block_w = (inner_w - join_w * (n - 1)) // n
        block_h = 220
        by = py0 + 130

        formula = "   →   ".join(s[3] for s in shots)
        d.text((x0 + panel_w / 2, by + block_h + 36), formula, font=rule_f, fill=MUTED, anchor="mt")
        d.text((x0 + panel_w / 2, by + block_h + 72), panel["verdict"], font=body_f, fill=TEXT, anchor="mt")

        for j, (color, name, framing, _rule) in enumerate(shots):
            bx = inner_x0 + j * (block_w + join_w)
            _shot_block(d, (bx, by, bx + block_w, by + block_h), color, name, framing, "", fonts)
            if j < n - 1:
                jx = bx + block_w + join_w / 2
                jy = by + block_h / 2
                # faint connector
                d.line((bx + block_w + 4, jy, bx + block_w + join_w - 4, jy), fill=EDGE, width=2)
                _badge(d, jx, jy, panel["kind"], mono)

    # Footer rule reminder
    foot = load_font("mono-medium", 15)
    d.text(
        (72, height - 48),
        "camera family  (front | side)    ×    framing  (wide | tight)    —    never the same pair twice in a row",
        font=foot,
        fill=DIM,
    )
    return img


def ease_in_out(t: float) -> float:
    if t <= 0:
        return 0.0
    if t >= 1:
        return 1.0
    return t * t * (3 - 2 * t)


def frame_state(anim_t: float, duration: float = 7.0) -> dict:
    """Map animation time (0..duration) to timeline playhead and effects.

    0.0–0.5s  hold at the start
    0.5–5.3s  playhead travels 0 → 48s
    5.3–7.0s  hold on the sign-off while QC chips light up
    """
    hold, sweep, end = 0.5, 5.3, duration
    if anim_t <= hold:
        playhead = 1.2
        chips = 0.0
    elif anim_t <= sweep:
        u = ease_in_out((anim_t - hold) / (sweep - hold))
        playhead = 1.2 + u * (45.2 - 1.2)
        chips = 0.0
    else:
        playhead = 45.2
        chips = ease_in_out((anim_t - sweep) / max(0.01, end - sweep))

    # Flash when the playhead is close to a cut.
    flash = 0.0
    for cut in CUTS:
        dist = abs(playhead - cut)
        if dist < 0.7:
            flash = max(flash, 1.0 - dist / 0.7)
    return {"playhead": playhead, "chips": chips, "flash": flash}


def build_gif(path: Path, fps: int = 12, seconds: float = 7.0, width: int = 960) -> None:
    n = int(round(seconds * fps))
    src_w, src_h = 1920, 1000
    tmp = Path(tempfile.mkdtemp(prefix="cutmaster-gif-"))
    try:
        for i in range(n):
            anim_t = i / fps
            state = frame_state(anim_t, seconds)
            frame = draw_timeline(
                src_w,
                src_h,
                playhead_t=state["playhead"],
                cut_flash=state["flash"],
                chip_progress=state["chips"],
                reveal_captions=True,
            )
            # Scale to the delivery width with a high-quality filter.
            h = int(round(src_h * (width / src_w)))
            if width != src_w:
                frame = frame.resize((width, h), Image.Resampling.LANCZOS)
            frame.save(tmp / f"{i:03d}.png")

        palette = tmp / "palette.png"
        # Palette-optimized GIF, no dither (flat UI, keeps type sharp).
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-framerate",
                str(fps),
                "-i",
                str(tmp / "%03d.png"),
                "-vf",
                "palettegen=max_colors=64:stats_mode=full",
                str(palette),
            ],
            check=True,
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-hide_banner",
                "-loglevel",
                "error",
                "-framerate",
                str(fps),
                "-i",
                str(tmp / "%03d.png"),
                "-i",
                str(palette),
                "-lavfi",
                "paletteuse=dither=none",
                "-loop",
                "0",
                str(path),
            ],
            check=True,
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build the synthetic README images for cutmaster.")
    parser.add_argument("--out", default=str(ASSETS), help="Output directory (default: <repo>/assets)")
    parser.add_argument(
        "--only",
        choices=["hero", "pipeline", "adjacency", "gif", "all"],
        default="all",
        help="Build a single asset (default: all)",
    )
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    only = args.only

    if only in ("hero", "all"):
        hero = draw_timeline(1920, 1000, playhead_t=22.0, chip_progress=1.0)
        dest = out / "timeline-hero.png"
        hero.save(dest, "PNG", optimize=True)
        print(f"wrote {dest}  {dest.stat().st_size} bytes  {hero.size}")

    if only in ("pipeline", "all"):
        pipe = draw_pipeline(1920, 860)
        dest = out / "pipeline.png"
        pipe.save(dest, "PNG", optimize=True)
        print(f"wrote {dest}  {dest.stat().st_size} bytes  {pipe.size}")

    if only in ("adjacency", "all"):
        adj = draw_adjacency(1920, 820)
        dest = out / "adjacency.png"
        adj.save(dest, "PNG", optimize=True)
        print(f"wrote {dest}  {dest.stat().st_size} bytes  {adj.size}")

    if only in ("gif", "all"):
        dest = out / "timeline-loop.gif"
        build_gif(dest, fps=12, seconds=7.0, width=960)
        print(f"wrote {dest}  {dest.stat().st_size} bytes")


if __name__ == "__main__":
    main()
