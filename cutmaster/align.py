"""Align a narration track to a script with Whisper word timestamps.

The narration is never cut or retimed. This script only measures it: it
transcribes with openai-whisper, maps each script line onto word times, and
snaps line edges to nearby speech onsets and offsets.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from .common import (
    add_config_argument,
    alignment_path,
    ffprobe_duration,
    load_config,
    narration_path,
    read_script_lines,
    rms_envelope,
    run,
    script_path,
    snap_offset_before,
    snap_onset,
    work_dir,
)


def tokens(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower(), flags=re.UNICODE)


WHISPER_MISSING = """\
Whisper is not installed, so `align` cannot run. Options:
  1. Install it:  pip install -e ".[align]"   (run from the cutmaster folder, inside your virtualenv)
  2. Skip alignment: add --skip-align to `all`. Everything runs except the SRT captions.
  3. Bring your own: put an alignment.json in the work folder (see docs/faq.md)."""


def require_whisper() -> Any:
    try:
        import whisper
    except ImportError as exc:
        raise SystemExit(WHISPER_MISSING) from exc
    return whisper


def transcribe(wav: Path, model_name: str, language: str | None, prompt: str, cpu_only: bool) -> dict[str, Any]:
    whisper = require_whisper()
    kwargs: dict[str, Any] = {}
    if cpu_only:
        kwargs["device"] = "cpu"
    model = whisper.load_model(model_name, **kwargs)
    options: dict[str, Any] = {
        "word_timestamps": True,
        "verbose": False,
        "condition_on_previous_text": False,
        "temperature": 0.0,
    }
    if language:
        options["language"] = language
    if prompt:
        options["initial_prompt"] = prompt
    return model.transcribe(str(wav), **options)


def words_from_result(result: dict[str, Any]) -> list[dict[str, Any]]:
    words: list[dict[str, Any]] = []
    for segment in result.get("segments") or []:
        for word in segment.get("words") or []:
            text = (word.get("word") or word.get("w") or "").strip()
            if not text:
                continue
            words.append(
                {
                    "w": text,
                    "s": float(word.get("start", word.get("s", segment["start"]))),
                    "e": float(word.get("end", word.get("e", segment["end"]))),
                }
            )
        if not segment.get("words") and segment.get("text", "").strip():
            words.append(
                {
                    "w": segment["text"].strip(),
                    "s": float(segment["start"]),
                    "e": float(segment["end"]),
                }
            )
    return words


def score_match(line_tokens: list[str], stream: list[tuple[int, str]]) -> tuple[float, int]:
    if not line_tokens or not stream:
        return 0.0, 0
    i = 0
    matched = 0
    used = 0
    # Allow a small amount of extra filler in the transcript.
    limit = min(len(stream), len(line_tokens) * 3 + 8)
    for used in range(1, limit + 1):
        token = stream[used - 1][1]
        if i < len(line_tokens) and token == line_tokens[i]:
            matched += 1
            i += 1
            if i == len(line_tokens):
                return float(matched), used
    return float(matched), used


def align_lines(lines: list[str], words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    stream: list[tuple[int, str]] = []
    for index, word in enumerate(words):
        for token in tokens(word["w"]):
            stream.append((index, token))

    pos = 0
    result: list[dict[str, Any]] = []
    for line in lines:
        line_tokens = tokens(line)
        if not line_tokens:
            result.append({"start": None, "end": None, "text": line})
            continue
        window = 80 + len(line_tokens) * 3
        end_search = min(len(stream), pos + window)
        best: tuple[float, int, int] | None = None
        for start in range(pos, max(pos + 1, end_search)):
            score, consumed = score_match(line_tokens, stream[start:])
            if best is None or score > best[0] or (score == best[0] and start < best[1]):
                best = (score, start, consumed)
            if score >= 0.9 * len(line_tokens) and start - pos < 8:
                break
        if best and best[0] >= max(1.0, 0.4 * len(line_tokens)) and best[2] > 0:
            _, start, consumed = best
            i0 = stream[start][0]
            i1 = stream[min(start + consumed - 1, len(stream) - 1)][0]
            result.append({"start": words[i0]["s"], "end": words[i1]["e"], "text": line})
            pos = start + consumed
        else:
            result.append({"start": None, "end": None, "text": line})

    # Fill gaps by interpolation between neighbouring hits.
    known = [i for i, row in enumerate(result) if row["start"] is not None]
    for i, row in enumerate(result):
        if row["start"] is not None:
            continue
        prev = max((k for k in known if k < i), default=None)
        nxt = min((k for k in known if k > i), default=None)
        if prev is not None and nxt is not None:
            gap = nxt - prev
            t0 = result[prev]["end"]
            t1 = result[nxt]["start"]
            row["start"] = t0 + (t1 - t0) * (i - prev) / gap
            row["end"] = t0 + (t1 - t0) * (i + 1 - prev) / gap
        elif prev is not None:
            row["start"] = result[prev]["end"]
            row["end"] = result[prev]["end"]
        elif nxt is not None:
            row["start"] = result[nxt]["start"]
            row["end"] = result[nxt]["start"]
        elif words:
            row["start"] = words[0]["s"]
            row["end"] = words[-1]["e"]
        else:
            row["start"] = 0.0
            row["end"] = 0.0
    return result


def snap_lines(rows: list[dict[str, Any]], db: list[float], duration: float) -> list[dict[str, Any]]:
    starts = [snap_onset(db, float(row["start"])) for row in rows]
    out: list[dict[str, Any]] = []
    for i, row in enumerate(rows):
        start = starts[i]
        nxt = starts[i + 1] if i + 1 < len(starts) else duration
        end = snap_offset_before(db, nxt)
        out.append({"start": start, "end": max(end, start + 0.3), "text": row["text"]})
    return out


def wav16k(src: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(src),
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(dest),
        ]
    )
    return dest


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m cutmaster align",
        description="Align narration to a script with openai-whisper and write alignment.json."
    )
    add_config_argument(parser)
    parser.add_argument("--narration", help="Override the narration path in the config")
    parser.add_argument("--script", help="Override the script path in the config")
    parser.add_argument("--output", help="Where to write alignment JSON (default: build/alignment.json)")
    parser.add_argument("--model", help="Whisper model name (default: from config, or medium)")
    parser.add_argument("--language", help="Language code passed to Whisper (default: from config)")
    parser.add_argument("--prompt", help="Optional initial prompt for Whisper")
    parser.add_argument("--cpu", action="store_true", help="Force Whisper to run on CPU")
    parser.add_argument("--skip-snap", action="store_true", help="Do not snap line edges to speech")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    src = Path(args.narration).expanduser() if args.narration else narration_path(cfg)
    if not src.exists():
        raise SystemExit(f"narration not found: {src}")
    script = Path(args.script).expanduser() if args.script else script_path(cfg)
    dest = alignment_path(cfg, args.output)
    model_name = args.model or cfg.get("whisper_model") or "medium"
    language = args.language if args.language is not None else cfg.get("language")
    prompt = args.prompt if args.prompt is not None else cfg.get("whisper_prompt", "")

    require_whisper()  # fail early, before any audio is converted
    wav = wav16k(src, work_dir(cfg) / "narration_16k.wav")
    print(f"transcribing {src} with whisper model {model_name} ...")
    result = transcribe(wav, model_name, language, prompt, args.cpu)
    words = words_from_result(result)
    duration = ffprobe_duration(src)

    if script and script.exists():
        lines = read_script_lines(script)
        aligned = align_lines(lines, words)
        if not args.skip_snap:
            db = rms_envelope(src)
            duration = max(duration, len(db) * 0.01)
            aligned = snap_lines(aligned, db, duration)
    else:
        if script and not script.exists():
            print(f"script not found ({script}); using Whisper segments", file=sys.stderr)
        aligned = [
            {"start": float(seg["start"]), "end": float(seg["end"]), "text": seg.get("text", "").strip()}
            for seg in (result.get("segments") or [])
            if seg.get("text", "").strip()
        ]

    payload = {
        "duration": duration,
        "model": model_name,
        "language": result.get("language") or language,
        "words": words,
        "lines": aligned,
        "text": result.get("text", ""),
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    for i, row in enumerate(aligned, 1):
        print(f"{i:3d} {row['start']:7.2f}-{row['end']:7.2f} {row['text'][:80]}")
    print(f"wrote {dest} ({len(aligned)} lines, {len(words)} words, {duration:.2f}s)")

