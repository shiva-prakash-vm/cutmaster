"""Build and validate an EDL from an episode config.

The narration timeline is the clock. Each cut names a clip and a source-in
point. Presenter shots may not sit back-to-back if they share both camera
family (front/side) and framing (wide/tight). Animation clips may hold their
last clean frame if the beat is longer than the usable source.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .common import (
    add_config_argument,
    ffprobe_duration,
    fps as cfg_fps,
    frames,
    load_config,
    resolve_path,
)


def clip_map(cfg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    clips = cfg.get("clips")
    if not clips:
        raise SystemExit("config is missing 'clips'")
    return clips


def cut_list(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    cuts = cfg.get("cuts")
    if not cuts:
        raise SystemExit("config is missing 'cuts'")
    return cuts


def kind_of(clip: dict[str, Any]) -> str:
    kind = clip.get("kind", "presenter")
    if kind in ("presenter", "P"):
        return "P"
    if kind in ("animation", "broll", "b-roll", "A"):
        return "A"
    raise SystemExit(f"unknown clip kind: {kind}")


def framing_of(clip: dict[str, Any], cut: dict[str, Any]) -> str:
    value = cut.get("framing", clip.get("framing", "wide"))
    if value in ("T", "tight", "cu", "CU", "MCU", "close"):
        return "tight"
    return "wide"


def family_of(clip: dict[str, Any]) -> str:
    value = str(clip.get("family", "front")).lower()
    if value in ("side", "s", "profile"):
        return "side"
    return "front"


def angle_of(clip: dict[str, Any], cut: dict[str, Any]) -> str:
    if cut.get("angle") or clip.get("angle"):
        return str(cut.get("angle") or clip.get("angle"))
    return f"{family_of(clip)}-{framing_of(clip, cut)}"


def last_good(clip: dict[str, Any], cut: dict[str, Any], path: Path) -> float:
    if "last" in cut:
        return float(cut["last"])
    if "last_good" in clip:
        return float(clip["last_good"])
    return ffprobe_duration(path)


def segments(cfg: dict[str, Any], *, probe: bool = True) -> list[dict[str, Any]]:
    rate = cfg_fps(cfg)
    clips = clip_map(cfg)
    cuts = cut_list(cfg)
    end = float(cfg.get("end") or cuts[-1]["t"])
    for i, cut in enumerate(cuts):
        if cut["clip"] not in clips:
            raise SystemExit(f"cut {i} refers to unknown clip '{cut['clip']}'")
    if probe:
        used = dict.fromkeys(resolve_path(clips[cut["clip"]]["path"]) for cut in cuts)
        missing = [str(path) for path in used if not path.exists()]
        if missing:
            raise SystemExit(
                f"missing media ({len(missing)} file{'s' if len(missing) != 1 else ''}); "
                "check the clip paths in your config:\n  " + "\n  ".join(missing)
            )
    out: list[dict[str, Any]] = []
    for i, cut in enumerate(cuts):
        name = cut["clip"]
        clip = clips[name]
        path = resolve_path(clip["path"])
        t0 = float(cut["t"])
        t1 = float(cuts[i + 1]["t"]) if i + 1 < len(cuts) else end
        n = frames(t1, rate) - frames(t0, rate)
        dur = n / rate
        src_in = float(cut.get("src_in", 0.0))
        kind = kind_of(clip)
        item: dict[str, Any] = {
            "i": i,
            "t0": frames(t0, rate) / rate,
            "t1": frames(t1, rate) / rate,
            "f0": frames(t0, rate),
            "n": n,
            "dur": dur,
            "kind": kind,
            "src": name,
            "si": src_in,
            "note": cut.get("note", ""),
            "path": path,
            "fr": framing_of(clip, cut),
            "family": family_of(clip) if kind == "P" else "",
            "angle": angle_of(clip, cut) if kind == "P" else "",
            "joins": [float(x) for x in clip.get("joins", [])],
            "filters": cut.get("filters", clip.get("filters", "")),
            "hold": 0.0,
        }
        if kind == "A":
            last = last_good(clip, cut, path) if probe else float(cut.get("last", clip.get("last_good", src_in + dur)))
            item["last"] = last
            avail = last - src_in
            item["hold"] = max(0.0, dur - avail)
        out.append(item)
    return out


def camera(item: dict[str, Any]) -> tuple[str, str]:
    return (item["family"], item["fr"])


def check(cfg: dict[str, Any], segs: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    segs = segs if segs is not None else segments(cfg, probe=True)
    hold_max = float(cfg.get("hold_max", 1.6))
    used: dict[str, list[tuple[float, float, str]]] = {}
    unique_anim = cfg.get("unique_animations", True)

    for item in segs:
        if item["n"] <= 0:
            raise SystemExit(f"segment {item['i']} ({item['note']}) has no duration")
        if item["kind"] == "P":
            start, end = item["si"], item["si"] + item["dur"]
            for join in item["joins"]:
                if start < join - 0.02 and end > join + 0.02:
                    raise SystemExit(
                        f"segment {item['i']} ({item['note']}) straddles a join at {join:.2f}s in {item['src']}"
                    )
            if not item["path"].exists():
                raise SystemExit(f"missing media: {item['path']}")
            duration = ffprobe_duration(item["path"])
            if end > duration - 0.05:
                raise SystemExit(
                    f"segment {item['i']} ({item['note']}) overruns {item['src']} "
                    f"({end:.2f}s > {duration:.2f}s)"
                )
            for a2, b2, note2 in used.get(item["src"], []):
                if not (end <= a2 + 0.01 or start >= b2 - 0.01):
                    raise SystemExit(
                        f"overlap on {item['src']}: {item['note']} ({start:.2f}-{end:.2f}) "
                        f"vs {note2} ({a2:.2f}-{b2:.2f})"
                    )
            used.setdefault(item["src"], []).append((start, end, item["note"]))
        else:
            if item["hold"] > hold_max + 1e-6:
                raise SystemExit(
                    f"animation {item['src']} hold {item['hold']:.2f}s exceeds hold_max {hold_max}"
                )
            if not item["path"].exists():
                raise SystemExit(f"missing media: {item['path']}")

    for left, right in zip(segs, segs[1:]):
        if left["kind"] == "P" and right["kind"] == "P":
            if left["src"] == right["src"]:
                raise SystemExit(
                    f"same presenter source back-to-back: {left['note']} then {right['note']} ({left['src']})"
                )
            if camera(left) == camera(right):
                raise SystemExit(
                    "adjacent presenter shots share camera family and framing: "
                    f"{left['note']} and {right['note']} {camera(left)}"
                )
            if left["angle"] == right["angle"]:
                raise SystemExit(
                    f"same angle back-to-back: {left['note']} and {right['note']} ({left['angle']})"
                )

    if unique_anim:
        anims = [item["src"] for item in segs if item["kind"] == "A"]
        if len(anims) != len(set(anims)):
            raise SystemExit("an animation clip is used more than once (set unique_animations to false to allow this)")
    return segs


def print_edl(segs: list[dict[str, Any]]) -> None:
    presenter = sum(item["dur"] for item in segs if item["kind"] == "P")
    animation = sum(item["dur"] for item in segs if item["kind"] == "A")
    for item in segs:
        angle = item.get("angle", "") or ""
        print(
            f"{item['i']:3d} {item['t0']:7.2f} {item['dur']:6.2f} {item['kind']} "
            f"{item['src']:20s} in {item['si']:6.2f} {angle:16s} hold {item['hold']:.2f}  {item['note']}"
        )
    total = segs[-1]["t0"] + segs[-1]["dur"] if segs else 0.0
    print(
        f"presenter {presenter:.1f}s  animation {animation:.1f}s  "
        f"total {total:.2f}s  animations {sum(1 for s in segs if s['kind']=='A')}"
    )


def serialize(segs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for item in segs:
        row = dict(item)
        row["path"] = str(item["path"])
        out.append(row)
    return out


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m cutmaster edl",
        description="Validate an episode EDL and print the cut list. Enforces the presenter adjacency rule."
    )
    add_config_argument(parser)
    parser.add_argument("--json", dest="json_out", help="Write the resolved segment list as JSON")
    parser.add_argument(
        "--skip-probe",
        action="store_true",
        help="Skip ffprobe duration checks (still applies adjacency and overlap rules that do not need media)",
    )
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    if args.skip_probe:
        segs = segments(cfg, probe=False)
        # Adjacency and structure only
        for left, right in zip(segs, segs[1:]):
            if left["kind"] == "P" and right["kind"] == "P":
                if left["src"] == right["src"]:
                    raise SystemExit(f"same presenter source back-to-back: {left['src']}")
                if camera(left) == camera(right):
                    raise SystemExit(f"adjacent presenter shots share family and framing: {camera(left)}")
        print_edl(segs)
    else:
        segs = check(cfg)
        print_edl(segs)
    if args.json_out:
        path = Path(args.json_out)
        path.write_text(json.dumps(serialize(segs), indent=2), encoding="utf-8")
        print(f"wrote {path}")

