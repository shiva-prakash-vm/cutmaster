#!/usr/bin/env python3
"""Quality-check a rendered master: duration, freezedetect, blackdetect, loudness."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (
    add_config_argument,
    extract_json_blob,
    ffprobe_duration,
    load_config,
    narration_path,
    out_dir,
    output_name,
    run,
    work_dir,
)
from edl import segments as build_segments


def parse_tagged(text: str, tag: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    current: dict[str, str] | None = None
    prefix = f"{tag}:"
    for line in text.splitlines():
        if prefix in line:
            body = line.split(prefix, 1)[1].strip()
            # e.g. freeze_start: 12.34   or   freeze_duration: 0.80
            key, _, value = body.partition(":")
            key, value = key.strip(), value.strip()
            if key.endswith("_start") or current is None:
                current = {key: value}
                rows.append(current)
            else:
                current[key] = value
    return rows


def measure_loudness(path: Path, cfg: dict[str, Any]) -> dict[str, Any]:
    target_i = cfg.get("loudness_i", -14)
    target_tp = cfg.get("loudness_tp", -1.0)
    target_lra = cfg.get("loudness_lra", 11)
    filt = f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json"
    result = run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-af", filt, "-f", "null", "-"],
        capture=True,
        check=True,
    )
    text = (result.stderr or "") + (result.stdout or "")
    return extract_json_blob(text)


def run_filter(path: Path, vf: str) -> str:
    result = run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-vf", vf, "-an", "-f", "null", "-"],
        capture=True,
        check=False,
    )
    # filter logs are written even when the process succeeds
    return (result.stderr or "") + (result.stdout or "")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="QC a master MP4: duration vs narration, freezedetect, blackdetect, loudness."
    )
    add_config_argument(parser)
    parser.add_argument("--input", help="Master MP4 to check (default: out/<name>_master.mp4)")
    parser.add_argument(
        "--freeze-duration",
        type=float,
        default=0.5,
        help="Minimum freeze length in seconds for freezedetect (default: 0.5)",
    )
    parser.add_argument(
        "--freeze-noise",
        default="-60dB",
        help="freezedetect noise tolerance (default: -60dB)",
    )
    parser.add_argument("--json", dest="json_out", help="Write the report as JSON")
    args = parser.parse_args()

    cfg = load_config(args.config)
    master = Path(args.input).expanduser() if args.input else out_dir(cfg) / f"{output_name(cfg)}_master.mp4"
    if not master.exists():
        raise SystemExit(f"master not found: {master}")

    segs = build_segments(cfg, probe=False)
    timeline = segs[-1]["t0"] + segs[-1]["dur"] if segs else None
    video_dur = ffprobe_duration(master)
    narration = narration_path(cfg)
    narr_dur = ffprobe_duration(narration) if narration.exists() else None

    issues: list[str] = []
    if timeline is not None and abs(video_dur - timeline) > 0.08:
        issues.append(f"duration {video_dur:.3f}s differs from EDL end {timeline:.3f}s")
    if narr_dur is not None and video_dur + 0.05 < narr_dur:
        issues.append(f"video {video_dur:.3f}s is shorter than narration {narr_dur:.3f}s")

    print("freezedetect ...")
    freeze_log = run_filter(
        master, f"freezedetect=n={args.freeze_noise}:d={args.freeze_duration}"
    )
    freezes = parse_tagged(freeze_log, "lavfi.freezedetect")
    # Ignore a planned end-card hold: freeze that starts within fade_out of the end.
    fade = float(cfg.get("fade_out", 1.0))
    unexpected = []
    for row in freezes:
        start = float(row.get("freeze_start", "nan"))
        if start + fade < video_dur - 0.05:
            unexpected.append(row)
    if unexpected:
        issues.append(f"{len(unexpected)} freeze(s) longer than {args.freeze_duration}s")

    print("blackdetect ...")
    black_log = run_filter(master, "blackdetect=d=0.2:pic_th=0.98")
    blacks = parse_tagged(black_log, "lavfi.blackdetect")
    if blacks:
        issues.append(f"{len(blacks)} black interval(s) of at least 0.2s")

    print("loudness ...")
    loud = measure_loudness(master, cfg)
    target_i = float(cfg.get("loudness_i", -14))
    target_tp = float(cfg.get("loudness_tp", -1.0))
    try:
        measured_i = float(loud["input_i"])
        measured_tp = float(loud["input_tp"])
    except (KeyError, TypeError, ValueError):
        issues.append("could not read loudnorm measurement")
        measured_i = measured_tp = None
    else:
        if abs(measured_i - target_i) > 0.7:
            issues.append(f"integrated loudness {measured_i} LUFS (target {target_i})")
        if measured_tp > target_tp + 0.15:
            issues.append(f"true peak {measured_tp} dBTP exceeds {target_tp}")

    report = {
        "input": str(master),
        "video_duration": video_dur,
        "timeline_duration": timeline,
        "narration_duration": narr_dur,
        "freezes": freezes,
        "blacks": blacks,
        "loudness": loud,
        "issues": issues,
        "ok": not issues,
    }

    dest = work_dir(cfg) / "qc_report.json"
    dest.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"video     {video_dur:.3f}s")
    if timeline is not None:
        print(f"EDL end   {timeline:.3f}s")
    if narr_dur is not None:
        print(f"narration {narr_dur:.3f}s")
    if measured_i is not None:
        print(f"loudness  I={measured_i} LUFS  TP={measured_tp} dBTP  LRA={loud.get('input_lra')}")
    print(f"freezes   {len(freezes)} (unexpected {len(unexpected)})")
    print(f"blacks    {len(blacks)}")
    if issues:
        print("ISSUES:")
        for issue in issues:
            print(f"  - {issue}")
        print(f"report {dest}")
        raise SystemExit(1)
    print(f"QC passed  {dest}")


if __name__ == "__main__":
    main()
