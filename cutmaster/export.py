"""Export the edit list so a person can finish the episode in a pro editor.

  fcpxml    Final Cut Pro (FCPXML 1.9). DaVinci Resolve also imports it.
  premiere  Premiere Pro (Final Cut Pro 7 style XML, "xmeml" version 4).

Both files describe the same timeline that `render` builds:

  - one video track with the presenter and graphic clips, cut to the frame
  - the narration on its own audio track, untouched, as the master
  - times in whole frames of the episode frame rate (rational in FCPXML)
  - source media referenced by absolute path (nothing is copied or embedded)

Every file is re-read and checked against the edit list after it is written.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote
from xml.dom import minidom

from .common import (
    add_config_argument,
    fps as cfg_fps,
    frame_size,
    load_config,
    narration_path,
    out_dir,
    output_name,
    run,
)
from .edl import check, segments

TIGHT_SCALE = 1.3  # render.py crops presenter "tight" shots by this factor
FORMATS = ("fcpxml", "premiere")


# ----------------------------------------------------------------- media probe


def probe(path: Path) -> dict[str, Any]:
    """Facts about one media file, from ffprobe."""
    result = run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
        capture=True,
    )
    data = json.loads(result.stdout)
    video = next((s for s in data["streams"] if s["codec_type"] == "video"), None)
    audio = next((s for s in data["streams"] if s["codec_type"] == "audio"), None)
    info: dict[str, Any] = {
        "path": path.resolve(),
        "duration": Fraction(data["format"]["duration"]).limit_denominator(1_000_000),
        "has_video": video is not None,
        "has_audio": audio is not None,
    }
    if video:
        num, den = video["r_frame_rate"].split("/")
        info.update(width=int(video["width"]), height=int(video["height"]), rate=Fraction(int(num), int(den)))
    if audio:
        info.update(channels=int(audio["channels"]), sample_rate=int(audio["sample_rate"]))
    return info


# --------------------------------------------------------------------- timeline


def build_timeline(cfg: dict[str, Any], segs: list[dict[str, Any]]) -> dict[str, Any]:
    """The edit list as whole frames, ready for either writer."""
    rate = cfg_fps(cfg)
    width, height = frame_size(cfg)
    items: list[dict[str, Any]] = []
    media: dict[str, dict[str, Any]] = {}
    for seg in segs:
        name = seg["src"]
        if name not in media:
            media[name] = probe(seg["path"])
        n = seg["n"]
        avail = n
        if seg["kind"] == "A":
            avail = min(n, int((seg["last"] - seg["si"]) * rate + 1e-6))
        items.append(
            {
                "i": seg["i"],
                "name": name,
                "note": seg["note"],
                "kind": seg["kind"],
                "fr": seg["fr"],
                "start": seg["f0"],  # timeline position, frames
                "frames": n,
                "avail": avail,  # frames of real picture; the rest is a held last frame
                "src_in": int(round(seg["si"] * rate)),
            }
        )
    narration = narration_path(cfg)
    if not narration.exists():
        raise SystemExit(f"narration not found: {narration}")
    total = (items[-1]["start"] + items[-1]["frames"]) if items else 0
    return {
        "fps": rate,
        "width": width,
        "height": height,
        "name": output_name(cfg),
        "total": total,
        "items": items,
        "media": media,
        "narration": probe(narration),
    }


def warnings_for(tl: dict[str, Any]) -> list[str]:
    out = []
    for item in tl["items"]:
        held = item["frames"] - item["avail"]
        if held > 0:
            out.append(
                f"cut {item['i']} ({item['name']}): the last {held} frame(s) are a held frame in the render; "
                "the export leaves that stretch as a gap"
            )
    return out


# ---------------------------------------------------------------------- FCPXML


def fcp_time(frames: int, rate: int) -> str:
    return "0s" if frames == 0 else f"{frames}/{rate}s"


def fcp_fraction(value: Fraction) -> str:
    return "0s" if value == 0 else f"{value.numerator}/{value.denominator}s"


def frame_duration(rate: Fraction) -> str:
    inv = 1 / rate
    return f"{inv.numerator}/{inv.denominator}s"


def pretty(root: ET.Element, doctype: str) -> str:
    raw = ET.tostring(root, encoding="unicode")
    text = minidom.parseString(raw).toprettyxml(indent="  ")
    lines = text.splitlines()[1:]  # drop minidom's own declaration
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + doctype + "\n".join(lines) + "\n"


def write_fcpxml(tl: dict[str, Any], dest: Path) -> None:
    rate = tl["fps"]
    root = ET.Element("fcpxml", version="1.9")
    res = ET.SubElement(root, "resources")
    ET.SubElement(
        res,
        "format",
        id="r1",
        name=f"FFVideoFormat{tl['height']}p{rate}" if (tl["width"], tl["height"]) in ((1920, 1080), (1280, 720)) else "cutmaster",
        frameDuration=f"1/{rate}s",
        width=str(tl["width"]),
        height=str(tl["height"]),
        colorSpace="1-1-1 (Rec. 709)",
    )
    ids: dict[str, str] = {}
    clip_format: dict[str, str] = {}
    next_id = 2
    for name, info in tl["media"].items():
        fmt = "r1"
        if info.get("rate") != rate or info.get("width") != tl["width"] or info.get("height") != tl["height"]:
            fmt = f"r{next_id}"
            next_id += 1
            ET.SubElement(
                res, "format", id=fmt, frameDuration=frame_duration(info["rate"]),
                width=str(info["width"]), height=str(info["height"]),
            )
        ids[name] = f"r{next_id}"
        clip_format[name] = fmt
        next_id += 1
        attrs = dict(
            id=ids[name], name=name, start="0s", duration=fcp_fraction(info["duration"]),
            hasVideo="1", format=fmt, videoSources="1", src=info["path"].as_uri(),
        )
        if info["has_audio"]:
            attrs.update(hasAudio="1", audioSources="1", audioChannels=str(info["channels"]),
                         audioRate=str(info["sample_rate"]))
        ET.SubElement(res, "asset", **attrs)
    narr = tl["narration"]
    narr_id = f"r{next_id}"
    ET.SubElement(
        res, "asset", id=narr_id, name="Narration (master)", start="0s", duration=fcp_fraction(narr["duration"]),
        hasAudio="1", audioSources="1", audioChannels=str(narr["channels"]), audioRate=str(narr["sample_rate"]),
        src=narr["path"].as_uri(),
    )

    library = ET.SubElement(root, "library")
    event = ET.SubElement(library, "event", name="cutmaster")
    project = ET.SubElement(event, "project", name=tl["name"])
    seq = ET.SubElement(
        project, "sequence", format="r1", duration=fcp_time(tl["total"], rate), tcStart="0s",
        tcFormat="NDF", audioLayout="stereo", audioRate="48k",
    )
    spine = ET.SubElement(seq, "spine")
    first = True
    for item in tl["items"]:
        info = tl["media"][item["name"]]
        if item["avail"] > 0:
            clip = ET.SubElement(
                spine, "asset-clip", ref=ids[item["name"]], offset=fcp_time(item["start"], rate),
                name=item["name"], start=fcp_time(item["src_in"], rate),
                duration=fcp_time(item["avail"], rate), format=clip_format[item["name"]], tcFormat="NDF",
            )
            if item["note"]:
                ET.SubElement(clip, "note").text = item["note"]
            if item["kind"] == "P" and item["fr"] == "tight":
                ET.SubElement(clip, "adjust-transform", scale=f"{TIGHT_SCALE} {TIGHT_SCALE}")
            if info["has_audio"]:
                # The narration is the only sound, as in `render`.
                ET.SubElement(clip, "adjust-volume", amount="-96dB")
            if first:
                # Narration rides under the first clip; its offset is in that clip's own time.
                ET.SubElement(
                    clip, "asset-clip", ref=narr_id, lane="-1", offset=fcp_time(item["src_in"], rate),
                    name="Narration (master)", start="0s", duration=fcp_time(tl["total"], rate),
                    audioRole="dialogue",
                )
                first = False
        held = item["frames"] - item["avail"]
        if held > 0:
            ET.SubElement(
                spine, "gap", name=f"Held last frame ({item['name']})",
                offset=fcp_time(item["start"] + item["avail"], rate), duration=fcp_time(held, rate),
            )
    dest.write_text(pretty(root, "<!DOCTYPE fcpxml>\n"), encoding="utf-8")


# ----------------------------------------------------------------------- xmeml


def rate_el(parent: ET.Element, rate: int) -> None:
    r = ET.SubElement(parent, "rate")
    ET.SubElement(r, "timebase").text = str(rate)
    ET.SubElement(r, "ntsc").text = "FALSE"


def text_el(parent: ET.Element, tag: str, value: Any) -> ET.Element:
    el = ET.SubElement(parent, tag)
    el.text = str(value)
    return el


def pathurl(path: Path) -> str:
    return "file://localhost" + quote(str(path.resolve()))


def to_frames(seconds: Fraction, rate: int) -> int:
    return int(seconds * rate)


def write_xmeml(tl: dict[str, Any], dest: Path) -> None:
    rate = tl["fps"]
    root = ET.Element("xmeml", version="4")
    seq = ET.SubElement(root, "sequence", id="sequence-1")
    text_el(seq, "name", tl["name"])
    text_el(seq, "duration", tl["total"])
    rate_el(seq, rate)
    tc = ET.SubElement(seq, "timecode")
    rate_el(tc, rate)
    text_el(tc, "string", "00:00:00:00")
    text_el(tc, "frame", 0)
    text_el(tc, "displayformat", "NDF")
    media = ET.SubElement(seq, "media")

    video = ET.SubElement(media, "video")
    vfmt = ET.SubElement(ET.SubElement(video, "format"), "samplecharacteristics")
    rate_el(vfmt, rate)
    text_el(vfmt, "width", tl["width"])
    text_el(vfmt, "height", tl["height"])
    text_el(vfmt, "anamorphic", "FALSE")
    text_el(vfmt, "pixelaspectratio", "square")
    text_el(vfmt, "fielddominance", "none")
    vtrack = ET.SubElement(video, "track")

    file_ids: dict[str, str] = {}

    def file_el(parent: ET.Element, key: str, info: dict[str, Any], with_video: bool) -> None:
        if key in file_ids:
            ET.SubElement(parent, "file", id=file_ids[key])
            return
        file_ids[key] = f"file-{len(file_ids) + 1}"
        f = ET.SubElement(parent, "file", id=file_ids[key])
        text_el(f, "name", info["path"].name)
        text_el(f, "pathurl", pathurl(info["path"]))
        rate_el(f, rate)
        text_el(f, "duration", to_frames(info["duration"], rate))
        fmedia = ET.SubElement(f, "media")
        if with_video:
            sc = ET.SubElement(ET.SubElement(fmedia, "video"), "samplecharacteristics")
            rate_el(sc, rate)
            text_el(sc, "width", info["width"])
            text_el(sc, "height", info["height"])
        if info["has_audio"]:
            audio = ET.SubElement(fmedia, "audio")
            sc = ET.SubElement(audio, "samplecharacteristics")
            text_el(sc, "depth", 16)
            text_el(sc, "samplerate", info["sample_rate"])
            text_el(audio, "channelcount", info["channels"])

    for n, item in enumerate((x for x in tl["items"] if x["avail"] > 0), 1):
        info = tl["media"][item["name"]]
        ci = ET.SubElement(vtrack, "clipitem", id=f"clipitem-{n}")
        text_el(ci, "name", item["name"])
        text_el(ci, "enabled", "TRUE")
        text_el(ci, "duration", to_frames(info["duration"], rate))
        rate_el(ci, rate)
        text_el(ci, "start", item["start"])
        text_el(ci, "end", item["start"] + item["avail"])
        text_el(ci, "in", item["src_in"])
        text_el(ci, "out", item["src_in"] + item["avail"])
        file_el(ci, item["name"], info, with_video=True)
        if item["kind"] == "P" and item["fr"] == "tight":
            effect = ET.SubElement(ET.SubElement(ci, "filter"), "effect")
            text_el(effect, "name", "Basic Motion")
            text_el(effect, "effectid", "basic")
            text_el(effect, "effectcategory", "motion")
            text_el(effect, "effecttype", "motion")
            text_el(effect, "mediatype", "video")
            param = ET.SubElement(effect, "parameter")
            text_el(param, "parameterid", "scale")
            text_el(param, "name", "Scale")
            text_el(param, "valuemin", 0)
            text_el(param, "valuemax", 1000)
            text_el(param, "value", int(round(TIGHT_SCALE * 100)))
        if item["note"]:
            text_el(ET.SubElement(ci, "comments"), "mastercomment1", item["note"])

    narr = tl["narration"]
    audio = ET.SubElement(media, "audio")
    text_el(audio, "numOutputChannels", narr["channels"])
    afmt = ET.SubElement(ET.SubElement(audio, "format"), "samplecharacteristics")
    text_el(afmt, "depth", 16)
    text_el(afmt, "samplerate", narr["sample_rate"])
    for channel in range(1, narr["channels"] + 1):
        track = ET.SubElement(audio, "track")
        ci = ET.SubElement(track, "clipitem", id=f"clipitem-narration-{channel}")
        text_el(ci, "name", "Narration (master)")
        text_el(ci, "enabled", "TRUE")
        text_el(ci, "duration", to_frames(narr["duration"], rate))
        rate_el(ci, rate)
        text_el(ci, "start", 0)
        text_el(ci, "end", tl["total"])
        text_el(ci, "in", 0)
        text_el(ci, "out", tl["total"])
        file_el(ci, "narration", {**narr, "has_audio": True}, with_video=False)
        st = ET.SubElement(ci, "sourcetrack")
        text_el(st, "mediatype", "audio")
        text_el(st, "trackindex", channel)
    dest.write_text(pretty(root, "<!DOCTYPE xmeml>\n"), encoding="utf-8")


# ------------------------------------------------------------------ validation


def parse_time(value: str) -> Fraction:
    value = value.rstrip("s")
    return Fraction(value)


def check_fcpxml(path: Path, tl: dict[str, Any]) -> list[str]:
    """Re-read an FCPXML file and compare it with the edit list. Returns problems."""
    rate = tl["fps"]
    problems: list[str] = []
    root = ET.parse(path).getroot()
    if root.tag != "fcpxml":
        return [f"root element is {root.tag}, expected fcpxml"]
    res = root.find("resources")
    assets = {a.get("id"): a for a in res.findall("asset")}
    formats = {f.get("id") for f in res.findall("format")}
    seq = root.find("./library/event/project/sequence")
    if seq is None:
        return ["no sequence found"]
    if seq.get("format") not in formats:
        problems.append("sequence format is not defined in resources")
    if parse_time(seq.get("duration")) != Fraction(tl["total"], rate):
        problems.append("sequence duration does not match the edit list")
    for a in assets.values():
        src = a.get("src", "")
        if not src.startswith("file://") or not Path(src[len("file://"):].replace("%20", " ")).exists():
            problems.append(f"asset {a.get('name')} points at a missing file: {src}")
    spine = seq.find("spine")
    picture = [c for c in spine if c.tag == "asset-clip"]
    expected = [i for i in tl["items"] if i["avail"] > 0]
    if len(picture) != len(expected):
        problems.append(f"{len(picture)} picture clips, expected {len(expected)}")
    cursor = Fraction(0)
    for el in spine:
        offset = parse_time(el.get("offset"))
        if offset != cursor:
            problems.append(f"{el.tag} '{el.get('name')}' starts at {float(offset):.4f}s, expected {float(cursor):.4f}s")
        cursor = offset + parse_time(el.get("duration"))
    if cursor != Fraction(tl["total"], rate):
        problems.append("spine does not end at the sequence end")
    for el, item in zip(picture, expected):
        label = f"cut {item['i']}"
        if el.get("ref") not in assets:
            problems.append(f"{label}: ref {el.get('ref')} is not an asset")
        if el.get("name") != item["name"]:
            problems.append(f"{label}: clip is {el.get('name')}, expected {item['name']}")
        if parse_time(el.get("offset")) != Fraction(item["start"], rate):
            problems.append(f"{label}: offset mismatch")
        if parse_time(el.get("duration")) != Fraction(item["avail"], rate):
            problems.append(f"{label}: duration mismatch")
        if parse_time(el.get("start")) != Fraction(item["src_in"], rate):
            problems.append(f"{label}: source start mismatch")
        asset = assets.get(el.get("ref"))
        if asset is not None and parse_time(el.get("start")) + parse_time(el.get("duration")) > parse_time(asset.get("duration")):
            problems.append(f"{label}: runs past the end of its source")
    lanes = [c for c in spine.iter("asset-clip") if c.get("lane")]
    narration = [c for c in lanes if c.get("lane") == "-1"]
    if len(narration) != 1:
        problems.append("expected exactly one narration clip on lane -1")
    else:
        n = narration[0]
        if parse_time(n.get("duration")) != Fraction(tl["total"], rate):
            problems.append("narration does not span the whole episode")
        if n.get("audioRole") != "dialogue":
            problems.append("narration is not on the dialogue role")
    return problems


def check_xmeml(path: Path, tl: dict[str, Any]) -> list[str]:
    rate = tl["fps"]
    problems: list[str] = []
    root = ET.parse(path).getroot()
    if root.tag != "xmeml":
        return [f"root element is {root.tag}, expected xmeml"]
    seq = root.find("sequence")
    if int(seq.findtext("duration")) != tl["total"]:
        problems.append("sequence duration does not match the edit list")
    if int(seq.findtext("rate/timebase")) != rate:
        problems.append("sequence frame rate does not match")
    vtracks = seq.findall("./media/video/track")
    if len(vtracks) != 1:
        problems.append(f"{len(vtracks)} video tracks, expected 1")
    clips = vtracks[0].findall("clipitem") if vtracks else []
    expected = [i for i in tl["items"] if i["avail"] > 0]
    if len(clips) != len(expected):
        problems.append(f"{len(clips)} picture clips, expected {len(expected)}")
    files: dict[str, ET.Element] = {}
    for f in root.iter("file"):
        if f.findtext("pathurl"):
            files[f.get("id")] = f
    for ci, item in zip(clips, expected):
        label = f"cut {item['i']}"
        if ci.findtext("name") != item["name"]:
            problems.append(f"{label}: clip is {ci.findtext('name')}, expected {item['name']}")
        start, end = int(ci.findtext("start")), int(ci.findtext("end"))
        cin, cout = int(ci.findtext("in")), int(ci.findtext("out"))
        if start != item["start"] or end - start != item["avail"]:
            problems.append(f"{label}: timeline position or length mismatch")
        if cin != item["src_in"] or cout - cin != item["avail"]:
            problems.append(f"{label}: source range mismatch")
        if cout > int(ci.findtext("duration")):
            problems.append(f"{label}: runs past the end of its source")
        if ci.find("file").get("id") not in files:
            problems.append(f"{label}: file reference is not defined")
    for fid, f in files.items():
        url = f.findtext("pathurl")
        if not url.startswith("file://localhost") or not Path(unquote(url[len("file://localhost"):])).exists():
            problems.append(f"{fid}: points at a missing file: {url}")
    atracks = seq.findall("./media/audio/track")
    channels = tl["narration"]["channels"]
    if len(atracks) != channels:
        problems.append(f"{len(atracks)} audio tracks, expected {channels} for the narration")
    for track in atracks:
        items = track.findall("clipitem")
        if len(items) != 1 or items[0].findtext("name") != "Narration (master)":
            problems.append("an audio track does not hold exactly the narration")
            continue
        if int(items[0].findtext("start")) != 0 or int(items[0].findtext("end")) != tl["total"]:
            problems.append("narration does not span the whole episode")
    return problems


CHECKERS = {"fcpxml": check_fcpxml, "premiere": check_xmeml}
WRITERS = {"fcpxml": write_fcpxml, "premiere": write_xmeml}
SUFFIX = {"fcpxml": ".fcpxml", "premiere": "_premiere.xml"}


def export_all(cfg: dict[str, Any], formats: list[str], dest_dir: Path | None = None, probe_media: bool = True) -> list[Path]:
    """Write and verify the requested formats. Returns the files written."""
    segs = check(cfg) if probe_media else segments(cfg, probe=False)
    tl = build_timeline(cfg, segs)
    dest_dir = dest_dir or out_dir(cfg)
    dest_dir.mkdir(parents=True, exist_ok=True)
    for message in warnings_for(tl):
        print(f"note: {message}")
    written = []
    for fmt in formats:
        dest = dest_dir / f"{tl['name']}{SUFFIX[fmt]}"
        WRITERS[fmt](tl, dest)
        problems = CHECKERS[fmt](dest, tl)
        if problems:
            raise SystemExit(f"{dest.name} does not match the edit list:\n  - " + "\n  - ".join(problems))
        cuts = sum(1 for i in tl["items"] if i["avail"] > 0)
        print(f"wrote {dest}  ({cuts} clips, {tl['total']} frames at {tl['fps']} fps; checked against the edit list)")
        written.append(dest)
    return written


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m cutmaster export",
        description="Export the edit list as FCPXML (Final Cut Pro, DaVinci Resolve) and/or Premiere XML.",
    )
    add_config_argument(parser)
    parser.add_argument(
        "--format", choices=[*FORMATS, "all"], default="all", help="fcpxml, premiere or all (default: all)"
    )
    parser.add_argument("--output-dir", help="Where to write the files (default: out_dir from the config)")
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    formats = list(FORMATS) if args.format == "all" else [args.format]
    export_all(cfg, formats, Path(args.output_dir).expanduser() if args.output_dir else None)
