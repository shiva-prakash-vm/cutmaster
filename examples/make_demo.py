"""Generate a tiny synthetic episode you can run cutmaster on, with nothing to download.

Everything is made with FFmpeg's built-in test sources, so no real footage or
audio is involved:

  - narration.wav        four tone bursts that stand in for spoken lines
  - host_*.mp4           three animated gradients standing in for presenter takes
  - graphic_*.mp4        two animated test patterns standing in for graphics
  - alignment.json       hand-written word timings (Whisper cannot transcribe tones)

Run from anywhere:

    python examples/make_demo.py
    python -m cutmaster all --config examples/demo/config.json
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

DEMO = Path(__file__).resolve().parent / "demo"
SRC = DEMO / "src"
SIZE = "1280x720"
FPS = 24
DURATION = 12

SCRIPT = [
    "Story comes first.",
    "Cut on the breath.",
    "Hold the frame.",
    "Say it plainly.",
]
# Speech windows (seconds) matching the tone bursts in the narration.
WINDOWS = [(0.3, 2.7), (3.3, 5.7), (6.3, 8.7), (9.3, 11.7)]


def ffmpeg(*args: str) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", *args]
    try:
        subprocess.run(cmd, check=True)
    except FileNotFoundError:
        sys.exit("ffmpeg was not found on PATH. Install FFmpeg and try again.")
    except subprocess.CalledProcessError:
        sys.exit("ffmpeg failed. This demo needs a build with the lavfi sources gradients, testsrc2 and testsrc.")


def video(name: str, source: str) -> None:
    ffmpeg(
        "-f", "lavfi", "-i", f"{source}{':' if '=' in source else '='}s={SIZE}:r={FPS}", "-t", str(DURATION),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
        str(SRC / f"{name}.mp4"),
    )


def main() -> None:
    SRC.mkdir(parents=True, exist_ok=True)
    (DEMO / "build").mkdir(exist_ok=True)

    # Narration: a 150 Hz tone with a syllable-like wobble, gated into four bursts.
    expr = "0.5*sin(2*PI*150*t)*(0.65+0.35*sin(2*PI*4*t))*lt(abs(mod(t,3)-1.5),1.2)"
    ffmpeg(
        "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={DURATION}",
        "-ac", "1", str(SRC / "narration.wav"),
    )

    video("host_front_wide", "gradients=c0=0x2f6fe4:c1=0x9cc7ff:c2=0x1d3f8f:nb_colors=3:speed=0.6")
    video("host_side_wide", "gradients=c0=0x1f9bb3:c1=0x9fe3ee:c2=0x136577:nb_colors=3:speed=0.6")
    video("host_front_tight", "gradients=c0=0x6a5ae0:c1=0xbdb4ff:c2=0x3b2fa0:nb_colors=3:speed=0.6")
    video("graphic_01", "testsrc2")
    video("graphic_02", "testsrc")

    (DEMO / "script.txt").write_text("\n".join(SCRIPT) + "\n", encoding="utf-8")

    words = []
    lines = []
    for text, (start, end) in zip(SCRIPT, WINDOWS):
        parts = text.rstrip(".").split()
        step = (end - start) / len(parts)
        for i, word in enumerate(parts):
            words.append({"w": word, "s": round(start + i * step, 3), "e": round(start + (i + 1) * step, 3)})
        lines.append({"start": start, "end": end, "text": text})
    alignment = {
        "duration": float(DURATION),
        "model": "synthetic",
        "language": "en",
        "words": words,
        "lines": lines,
        "text": " ".join(SCRIPT),
    }
    (DEMO / "build" / "alignment.json").write_text(json.dumps(alignment, indent=2), encoding="utf-8")

    config = {
        "fps": FPS,
        "width": 1280,
        "height": 720,
        "output_name": "demo",
        "narration": "src/narration.wav",
        "script": "script.txt",
        "work_dir": "build",
        "out_dir": "out",
        "notes": "episode_notes.md",
        "clips": {
            "host_front_wide": {"path": "src/host_front_wide.mp4", "kind": "presenter", "family": "front", "framing": "wide"},
            "host_side_wide": {"path": "src/host_side_wide.mp4", "kind": "presenter", "family": "side", "framing": "wide"},
            "host_front_tight": {"path": "src/host_front_tight.mp4", "kind": "presenter", "family": "front", "framing": "tight"},
            "graphic_01": {"path": "src/graphic_01.mp4", "kind": "animation", "last_good": 11.0},
            "graphic_02": {"path": "src/graphic_02.mp4", "kind": "animation", "last_good": 11.0},
        },
        "cuts": [
            {"t": 0.0, "clip": "host_front_wide", "note": "opening"},
            {"t": 3.0, "clip": "host_side_wide", "src_in": 1.0, "note": "angle change"},
            {"t": 6.0, "clip": "graphic_01", "note": "graphic on the beat"},
            {"t": 8.0, "clip": "host_front_tight", "src_in": 0.5, "note": "closer"},
            {"t": 10.0, "clip": "graphic_02", "note": "second graphic"},
        ],
        "end": float(DURATION),
    }
    (DEMO / "config.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    print(f"wrote demo inputs to {DEMO}")
    print("next: python -m cutmaster all --config examples/demo/config.json")


if __name__ == "__main__":
    main()
