"""Build an SRT file from a Whisper alignment (or from the script timings in it).

Long lines are split at sentence boundaries, preferably on a pause in the
narration. Cues wrap to at most two lines of about 42 characters.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import textwrap
from pathlib import Path
from typing import Any

from .common import (
    add_config_argument,
    alignment_path,
    load_config,
    narration_path,
    out_dir,
    output_name,
    rms_envelope,
    silence_runs,
)


def fmt(ts: float) -> str:
    ms = int(round(max(0.0, ts) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.?!…])\s+(?=\S)", text.strip())
    return [p for p in parts if p]


def wrap_cue(text: str, width: int = 42) -> str:
    if len(text) <= width:
        return text
    lines = textwrap.wrap(text, width=max(30, (len(text) + 1) // 2 + 4))
    if len(lines) > 2:
        lines = textwrap.wrap(text, width=width + 2)
    if len(lines) <= 2:
        return "\n".join(lines)
    mid = len(lines) // 2
    return "\n".join([" ".join(lines[:mid]), " ".join(lines[mid:])])


def split_on_pauses(
    start: float,
    end: float,
    text: str,
    pauses: list[tuple[float, float, float]],
) -> list[tuple[float, float, str]]:
    parts = split_sentences(text) if len(text) > 70 else [text]
    if len(parts) == 1:
        return [(start, end, text)]
    remaining = [p for p in pauses if start < p[0] < end]
    total = sum(len(p) for p in parts)
    acc = 0
    cur = start
    cues: list[tuple[float, float, str]] = []
    for part in parts[:-1]:
        acc += len(part)
        target = start + (end - start) * acc / total
        if remaining:
            best = min(remaining, key=lambda q: abs(q[0] - target))
            cut_end, cut_start = best[1], best[2]
            remaining = [q for q in remaining if q[0] > best[0]]
        else:
            cut_end = cut_start = target
        cues.append((cur, cut_end, part))
        cur = cut_start
    cues.append((cur, end, parts[-1]))
    return cues


def load_lines(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return data
    return data.get("lines") or []


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m cutmaster captions",
        description="Generate an SRT from alignment.json, splitting long lines on pauses."
    )
    add_config_argument(parser)
    parser.add_argument("--alignment", help="Alignment JSON (default: build/alignment.json)")
    parser.add_argument("--output", help="Destination .srt path (default: out/<name>.srt)")
    parser.add_argument("--width", type=int, default=42, help="Preferred caption line width (default: 42)")
    parser.add_argument("--threshold", type=float, default=-38.0, help="Silence threshold in dBFS (default: -38)")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    align = alignment_path(cfg, args.alignment)
    if not align.exists():
        raise SystemExit(
            f"alignment not found: {align}\n"
            "Run `python -m cutmaster align` first (needs Whisper: pip install -e \".[align]\"), "
            "or put an alignment.json there. `all --skip-align` skips captions when it is missing."
        )
    rows = load_lines(align)
    if not rows:
        raise SystemExit(f"no lines in {align}")

    pauses: list[tuple[float, float, float]] = []
    narration = narration_path(cfg)
    if narration.exists():
        db = rms_envelope(narration)
        pauses = silence_runs(db, threshold=args.threshold)

    cues: list[tuple[float, float, str]] = []
    for i, row in enumerate(rows):
        start = float(row["start"])
        end = float(row["end"])
        if i + 1 < len(rows):
            end = min(end, float(rows[i + 1]["start"]) - 0.05)
        cues.extend(split_on_pauses(start, end, row["text"], pauses))

    dest = Path(args.output).expanduser() if args.output else out_dir(cfg) / f"{output_name(cfg)}.srt"
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", encoding="utf-8") as handle:
        for n, (start, end, text) in enumerate(cues, 1):
            handle.write(f"{n}\n{fmt(start)} --> {fmt(max(end, start + 0.6))}\n{wrap_cue(text, args.width)}\n\n")
    print(f"wrote {dest} ({len(cues)} cues)")

