"""Shared helpers for the cutmaster pipeline."""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


# Relative paths in a config resolve against the folder that holds the config
# file, so a config works the same from any working directory.
_BASE: Path | None = None


def load_config(path: str | Path) -> dict[str, Any]:
    global _BASE
    path = Path(path).expanduser().resolve()
    if not path.exists():
        raise SystemExit(f"config not found: {path}")
    with path.open(encoding="utf-8") as handle:
        cfg = json.load(handle)
    cfg["_config_path"] = path
    _BASE = path.parent
    return cfg


def resolve_path(value: str | Path) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = (_BASE or Path.cwd()) / path
    return path


def work_dir(cfg: dict[str, Any]) -> Path:
    path = resolve_path(cfg.get("work_dir", "build"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def out_dir(cfg: dict[str, Any]) -> Path:
    path = resolve_path(cfg.get("out_dir", "out"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def output_name(cfg: dict[str, Any]) -> str:
    return str(cfg.get("output_name", "episode"))


def fps(cfg: dict[str, Any]) -> int:
    return int(cfg.get("fps", 24))


def frame_size(cfg: dict[str, Any]) -> tuple[int, int]:
    return int(cfg.get("width", 1920)), int(cfg.get("height", 1080))


def frames(seconds: float, rate: int) -> int:
    return int(round(seconds * rate))


def run(cmd: list[str], *, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess:
    kw: dict[str, Any] = {}
    if capture:
        kw["stdout"] = subprocess.PIPE
        kw["stderr"] = subprocess.PIPE
        kw["text"] = True
    result = subprocess.run(cmd, **kw)
    if check and result.returncode != 0:
        if capture and result.stderr:
            sys.stderr.write(result.stderr[-4000:])
        raise SystemExit(f"command failed ({result.returncode}): {' '.join(cmd[:8])}")
    return result


def ffprobe_duration(path: Path) -> float:
    result = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            str(path),
        ],
        capture=True,
    )
    return float(result.stdout.strip())


def ffprobe_frame_count(path: Path) -> int:
    result = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_frames",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=nb_read_frames",
            "-of",
            "csv=p=0",
            str(path),
        ],
        capture=True,
    )
    return int(result.stdout.strip())


def extract_json_blob(text: str) -> dict[str, Any]:
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise ValueError("no JSON object found in process output")
    return json.loads(match.group(0))


def add_config_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--config",
        required=True,
        help="Path to the episode JSON config (see examples/config.example.json)",
    )


def narration_path(cfg: dict[str, Any]) -> Path:
    if "narration" not in cfg:
        raise SystemExit("config is missing 'narration'")
    return resolve_path(cfg["narration"])


ALIGNMENT_FORMAT = """\
alignment.json is the narration's script as timed lines, in seconds from the start of the narration:
  {"lines": [{"start": 0.3, "end": 2.7, "text": "Story comes first."},
             {"start": 3.3, "end": 5.7, "text": "Cut on the breath."}]}
Any transcription tool can produce it, or you can write it by hand. Word timings may be added under
"words" and are kept but not used yet. Details: docs/alignment.md"""


def alignment_path(cfg: dict[str, Any], override: str | None = None) -> Path:
    """The timed script: the `alignment` config key, else alignment.json beside the config."""
    return resolve_path(override or cfg.get("alignment") or "alignment.json")


def missing_alignment_message(path: Path) -> str:
    return (
        f"alignment.json not found: {path}\n"
        "The captions step needs the narration's script as timed lines. Put the file there "
        "(or set the config's \"alignment\" key), or run `all` with --no-captions to skip captions.\n"
        + ALIGNMENT_FORMAT
    )


def read_alignment_lines(path: Path) -> list[dict[str, Any]]:
    """Load and check the timed lines, with an error that says what is wrong and what the format is."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"{path} is not valid JSON ({exc}).\n{ALIGNMENT_FORMAT}") from exc
    rows = data if isinstance(data, list) else data.get("lines") if isinstance(data, dict) else None
    if not rows:
        raise SystemExit(f"{path} has no \"lines\".\n{ALIGNMENT_FORMAT}")
    for number, row in enumerate(rows, 1):
        try:
            start, end, text = float(row["start"]), float(row["end"]), str(row["text"]).strip()
        except (KeyError, TypeError, ValueError):
            raise SystemExit(f"{path}: line {number} needs numeric \"start\" and \"end\" and a \"text\".\n{ALIGNMENT_FORMAT}")
        if not text or end <= start or start < 0:
            raise SystemExit(f"{path}: line {number} needs text and 0 <= start < end.\n{ALIGNMENT_FORMAT}")
    return rows


def rms_envelope(audio: Path, hop: float = 0.01) -> list[float]:
    """Return per-hop RMS in dBFS for a mono downmix of *audio*."""
    proc = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(audio),
            "-ac",
            "1",
            "-ar",
            "100",
            "-f",
            "s16le",
            "-",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr[-4000:].decode("utf-8", "replace"))
        raise SystemExit("ffmpeg failed while measuring RMS")
    data = proc.stdout
    samples = memoryview(data).cast("h")
    # 100 Hz sample rate and hop 0.01 s => 1 sample per hop.
    hop_samples = max(1, int(round(100 * hop)))
    out: list[float] = []
    for i in range(0, len(samples), hop_samples):
        chunk = samples[i : i + hop_samples]
        if not chunk:
            break
        acc = 0.0
        for value in chunk:
            acc += float(value) * float(value)
        mean = acc / len(chunk)
        if mean <= 1e-12:
            out.append(-96.0)
        else:
            # 20 * log10(rms / 32768)
            out.append(20.0 * math.log10(math.sqrt(mean) / 32768.0))
    return out


def silence_runs(
    db: list[float], threshold: float = -38.0, min_frames: int = 8, hop: float = 0.01
) -> list[tuple[float, float, float]]:
    """Return (mid, start, end) for silence runs at least *min_frames* hops long."""
    out: list[tuple[float, float, float]] = []
    i = 0
    n = len(db)
    while i < n:
        if db[i] <= threshold:
            k = i
            while k < n and db[k] <= threshold:
                k += 1
            if k - i >= min_frames:
                start = i * hop
                end = k * hop
                out.append(((start + end) / 2.0, start, end))
            i = k
        else:
            i += 1
    return out
