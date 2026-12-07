#!/usr/bin/env python3
"""Render EDL segments, mux the narration, and write master / proxy / upload encodes.

Segments are scaled to the configured frame size (default 1920×1080), with an
optional tight crop on presenter shots and a last-frame hold on animation
clips. The narration is loudnormed to the configured target (default −14 LUFS,
true peak −1 dBTP) and verified with a second measurement pass.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import (
    add_config_argument,
    extract_json_blob,
    ffprobe_duration,
    ffprobe_frame_count,
    fps as cfg_fps,
    frame_size,
    load_config,
    narration_path,
    out_dir,
    output_name,
    run,
    work_dir,
)
from edl import check, segments as build_segments


def cover_filter(width: int, height: int) -> str:
    return (
        f"scale={width}:{height}:force_original_aspect_ratio=increase:flags=lanczos,"
        f"crop={width}:{height}"
    )


def tight_filter(width: int, height: int) -> str:
    return (
        "crop=trunc(iw/1.3/2)*2:trunc(ih/1.3/2)*2:(iw-ow)/2:(ih-oh)/2,"
        f"scale={width}:{height}:flags=lanczos"
    )


def segment_vf(item: dict[str, Any], cfg: dict[str, Any], last_seg: bool) -> str:
    width, height = frame_size(cfg)
    rate = cfg_fps(cfg)
    parts: list[str] = []
    if item["kind"] == "A":
        parts.append(cover_filter(width, height))
        parts.append("unsharp=5:5:0.35:5:5:0.0")
        pad = int((item["hold"] + 1) * rate)
        parts.append(f"tpad=stop_mode=clone:stop={pad}")
    else:
        parts.append("setpts=PTS-STARTPTS")
        if item["fr"] == "tight":
            parts.append(tight_filter(width, height))
        else:
            parts.append(cover_filter(width, height))
    if item.get("filters"):
        parts.append(str(item["filters"]))
    parts += ["setsar=1", f"fps={rate}", "format=yuv420p"]
    if last_seg:
        fade = float(cfg.get("fade_out", 1.0))
        if fade > 0 and item["dur"] > fade:
            parts.append(f"fade=t=out:st={item['dur'] - fade:.3f}:d={fade}")
    return ",".join(parts)


def encode_args(cfg: dict[str, Any], crf: int | None = None) -> list[str]:
    rate = cfg_fps(cfg)
    return [
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        str(crf if crf is not None else int(cfg.get("crf", 18))),
        "-profile:v",
        "high",
        "-pix_fmt",
        "yuv420p",
        "-g",
        str(rate * 2),
        "-bf",
        "2",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-color_range",
        "tv",
        "-an",
    ]


def render_segment(item: dict[str, Any], cfg: dict[str, Any], dest: Path, last_seg: bool) -> tuple[int, int, int]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    vf = segment_vf(item, cfg, last_seg)
    cmd: list[str] = ["ffmpeg", "-v", "error", "-y", "-ss", f"{item['si']:.4f}"]
    if item["kind"] == "A":
        cmd += ["-t", f"{item['last'] - item['si']:.4f}"]
    cmd += ["-i", str(item["path"]), "-vf", vf, "-frames:v", str(item["n"])]
    cmd += encode_args(cfg)
    cmd.append(str(dest))
    run(cmd)
    got = ffprobe_frame_count(dest)
    return item["i"], got, item["n"]


def concat_segments(paths: list[Path], dest: Path) -> None:
    listing = dest.with_suffix(".txt")
    listing.write_text("".join(f"file '{path}'\n" for path in paths), encoding="utf-8")
    run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(listing),
            "-c",
            "copy",
            str(dest),
        ]
    )


def loudnorm_measure(path: Path, cfg: dict[str, Any]) -> dict[str, Any]:
    target_i = cfg.get("loudness_i", -14)
    target_tp = cfg.get("loudness_tp", -1.0)
    target_lra = cfg.get("loudness_lra", 11)
    filt = f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json"
    result = run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-af", filt, "-f", "null", "-"],
        capture=True,
    )
    # ffmpeg writes loudnorm JSON to stderr
    text = (result.stderr or "") + (result.stdout or "")
    return extract_json_blob(text)


def loudnorm_filter(cfg: dict[str, Any], measured: dict[str, Any] | None = None) -> str:
    target_i = cfg.get("loudness_i", -14)
    target_tp = cfg.get("loudness_tp", -1.0)
    target_lra = cfg.get("loudness_lra", 11)
    parts = [f"I={target_i}", f"TP={target_tp}", f"LRA={target_lra}"]
    if measured:
        parts += [
            f"measured_I={measured['input_i']}",
            f"measured_LRA={measured['input_lra']}",
            f"measured_TP={measured['input_tp']}",
            f"measured_thresh={measured['input_thresh']}",
            f"offset={measured['target_offset']}",
        ]
    parts.append("linear=true")
    return "loudnorm=" + ":".join(parts)


def mux_master(picture: Path, narration: Path, dest: Path, cfg: dict[str, Any], duration: float) -> dict[str, Any]:
    print("loudnorm pass 1 (measure) ...")
    measured = loudnorm_measure(narration, cfg)
    filt = loudnorm_filter(cfg, measured)
    print("mux + loudnorm pass 2 ...")
    run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(picture),
            "-i",
            str(narration),
            "-filter_complex",
            f"[1:a]aresample=48000,aformat=channel_layouts=stereo,{filt}[a]",
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-ar",
            "48000",
            "-ac",
            "2",
            "-t",
            f"{duration:.6f}",
            "-movflags",
            "+faststart",
            str(dest),
        ]
    )
    print("loudnorm verify ...")
    verified = loudnorm_measure(dest, cfg)
    return {"measured": measured, "verified": verified}


def write_proxy(master: Path, dest: Path) -> None:
    run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(master),
            "-vf",
            "scale=1280:720",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "26",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            str(dest),
        ]
    )


def write_upload(master: Path, dest: Path) -> None:
    run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(master),
            "-c:v",
            "libx264",
            "-preset",
            "slow",
            "-crf",
            "19",
            "-maxrate",
            "8M",
            "-bufsize",
            "16M",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "copy",
            "-movflags",
            "+faststart",
            str(dest),
        ]
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Render EDL segments and write the master, 720p proxy, and upload encode."
    )
    add_config_argument(parser)
    parser.add_argument(
        "--only",
        help="Comma-separated segment indexes to re-render (default: all)",
    )
    parser.add_argument("--jobs", type=int, default=4, help="Parallel segment encodes (default: 4)")
    parser.add_argument("--segs-only", action="store_true", help="Render segments and stop (no mux)")
    parser.add_argument("--skip-proxy", action="store_true", help="Do not write the 720p review proxy")
    parser.add_argument("--skip-upload", action="store_true", help="Do not write the upload encode")
    parser.add_argument("--skip-check", action="store_true", help="Skip EDL validation")
    args = parser.parse_args()

    cfg = load_config(args.config)
    segs = build_segments(cfg, probe=not args.skip_check)
    if not args.skip_check:
        check(cfg, segs)

    only = None
    if args.only:
        only = {int(x.strip()) for x in args.only.split(",") if x.strip()}

    segs_dir = work_dir(cfg) / "segs"
    segs_dir.mkdir(parents=True, exist_ok=True)
    todo = [item for item in segs if only is None or item["i"] in only]
    last_index = segs[-1]["i"] if segs else -1

    def job(item: dict[str, Any]) -> tuple[int, int, int]:
        dest = segs_dir / f"s{item['i']:02d}.mp4"
        print(f"segment {item['i']:02d} {item['kind']} {item['src']} {item['dur']:.2f}s")
        return render_segment(item, cfg, dest, item["i"] == last_index)

    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        results = list(pool.map(job, todo))
    bad = [row for row in results if row[1] != row[2]]
    print(f"segments rendered: {len(results)}; frame mismatches: {bad or 'none'}")
    if bad:
        raise SystemExit("one or more segments did not have the expected frame count")

    if args.segs_only:
        listing = segs_dir / "list.txt"
        listing.write_text("".join(f"file 's{item['i']:02d}.mp4'\n" for item in segs), encoding="utf-8")
        print(f"wrote {listing}")
        return

    missing = [item for item in segs if not (segs_dir / f"s{item['i']:02d}.mp4").exists()]
    if missing:
        raise SystemExit(f"missing rendered segments: {[item['i'] for item in missing]}")

    picture = work_dir(cfg) / "picture.mp4"
    concat_segments([segs_dir / f"s{item['i']:02d}.mp4" for item in segs], picture)

    duration = segs[-1]["t0"] + segs[-1]["dur"] if segs else 0.0
    dest_dir = out_dir(cfg)
    name = output_name(cfg)
    master = dest_dir / f"{name}_master.mp4"
    narration = narration_path(cfg)
    if not narration.exists():
        raise SystemExit(f"narration not found: {narration}")
    stats = mux_master(picture, narration, master, cfg, duration)
    print(f"master {master}  ({ffprobe_duration(master):.2f}s)")
    verified = stats["verified"]
    print(
        "loudness  I={input_i} LUFS  TP={input_tp} dBTP  LRA={input_lra}".format(
            **{k: verified.get(k, "?") for k in ("input_i", "input_tp", "input_lra")}
        )
    )
    (work_dir(cfg) / "loudnorm.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")

    if not args.skip_proxy:
        proxy = dest_dir / f"{name}_proxy.mp4"
        write_proxy(master, proxy)
        print(f"proxy  {proxy}")
    if not args.skip_upload:
        upload = dest_dir / f"{name}_upload.mp4"
        write_upload(master, upload)
        print(f"upload {upload}")


if __name__ == "__main__":
    main()
