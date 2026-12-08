"""Command line entry point: ``python -m cutmaster <command>``."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from typing import Any, Callable

from . import __version__
from .common import alignment_path, load_config, out_dir, work_dir
from .notes import notes_path, print_notes, read_notes

# command -> (module, one-line help)
COMMANDS: dict[str, tuple[str, str]] = {
    "align": ("align", "Align the narration to the script with Whisper (writes alignment.json)"),
    "edl": ("edl", "Validate the edit list and enforce the adjacency rule"),
    "render": ("render", "Render segments, then write the master, proxy and upload encode"),
    "captions": ("captions", "Write an SRT from the alignment"),
    "export": ("export", "Export the edit list as FCPXML (Final Cut, Resolve) and Premiere XML"),
    "qc": ("qc", "Check the master: duration, freezes, black frames, loudness"),
    "notes": ("notes", "Add or list episode notes (lessons for the next episode)"),
}

USAGE = """\
usage: python -m cutmaster <command> --config CONFIG [options]

Turn a voiceover, presenter takes and graphics into a finished, checked YouTube episode.

commands:
  align      {align}
  edl        {edl}
  render     {render}
  captions   {captions}
  export     {export}
  qc         {qc}
  notes      {notes}
  all        Run the whole pipeline in order: align, edl, render, captions, export, qc

Run `python -m cutmaster <command> --help` for the options of one command.
""".format(**{k: v[1] for k, v in COMMANDS.items()})


def _entry(command: str) -> Callable[[list[str] | None], None]:
    module = importlib.import_module(f".{COMMANDS[command][0]}", __package__)
    return module.main


def run_all(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m cutmaster all",
        description=(
            "Run align, edl, render, captions, export and qc in order. Stops at the first failure. "
            "Prints the episode notes first, and writes build/run_report.json."
        ),
    )
    parser.add_argument("--config", required=True, help="Path to the episode JSON config")
    parser.add_argument(
        "--realign",
        action="store_true",
        help="Run Whisper even if alignment.json already exists (it is reused by default)",
    )
    parser.add_argument(
        "--skip-align",
        action="store_true",
        help="Never run Whisper. If alignment.json is missing, the captions step is skipped with a warning",
    )
    parser.add_argument("--jobs", type=int, default=4, help="Parallel segment encodes (default: 4)")
    parser.add_argument("--skip-proxy", action="store_true", help="Do not write the 720p review proxy")
    parser.add_argument("--skip-upload", action="store_true", help="Do not write the upload encode")
    parser.add_argument("--skip-export", action="store_true", help="Do not write the FCPXML and Premiere XML")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)

    # Episode notes come first, so whoever runs the edit sees them before the work starts.
    notes: list[dict[str, str]] = []
    notes_file = None
    if cfg.get("notes"):
        notes_file = notes_path(cfg)
        notes = read_notes(notes_file)
        if notes:
            print_notes(notes_file, notes)
            print("Apply these to this episode before you present it.\n")
        else:
            print(f"Notes: {notes_file} (none yet)\n")

    have_alignment = alignment_path(cfg).exists()
    steps: list[tuple[str, list[str]]] = []
    base = ["--config", args.config]
    skipped: list[dict[str, Any]] = []
    if args.realign or (not args.skip_align and not have_alignment):
        steps.append(("align", base))
    write_captions = have_alignment or "align" in [name for name, _ in steps]
    steps.append(("edl", base))
    render_args = base + ["--jobs", str(args.jobs)]
    if args.skip_proxy:
        render_args.append("--skip-proxy")
    if args.skip_upload:
        render_args.append("--skip-upload")
    steps.append(("render", render_args))
    if write_captions:
        steps.append(("captions", base))
    else:
        reason = f"no alignment.json at {alignment_path(cfg)}"
        print(
            f"warning: captions skipped ({reason}). Run `python -m cutmaster align` "
            "(pip install -e \".[align]\") to get an SRT.\n",
            file=sys.stderr,
        )
        skipped.append({"step": "captions", "ok": True, "skipped": reason})
    if not args.skip_export:
        steps.append(("export", base))
    steps.append(("qc", base))

    report: dict[str, Any] = {
        "config": str(cfg["_config_path"]),
        "notes_file": str(notes_file) if notes_file else None,
        "notes": notes,
        "steps": list(skipped),
    }

    def finish(status: str) -> None:
        report["status"] = status
        dest = out_dir(cfg)
        report["outputs"] = (
            [{"file": f.name, "bytes": f.stat().st_size} for f in sorted(dest.iterdir()) if f.is_file()]
            if dest.exists()
            else []
        )
        qc_file = work_dir(cfg) / "qc_report.json"
        if qc_file.exists():
            qc = json.loads(qc_file.read_text(encoding="utf-8"))
            report["qc"] = {"ok": qc.get("ok"), "issues": qc.get("issues", [])}
        path = work_dir(cfg) / "run_report.json"
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"report {path}")

    for number, (command, command_args) in enumerate(steps, 1):
        print(f"\n[{number}/{len(steps)}] {command}")
        try:
            _entry(command)(command_args)
        except SystemExit as exc:
            report["steps"].append({"step": command, "ok": False})
            finish("failed")
            raise exc
        report["steps"].append({"step": command, "ok": True})
    print("\nDone.")
    if skipped:
        print("Note: no SRT was written (captions skipped; no alignment.json).", file=sys.stderr)
    finish("ok")


def main(argv: list[str] | None = None) -> None:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(USAGE)
        return
    if argv[0] in ("-V", "--version"):
        print(f"cutmaster {__version__}")
        return
    command, rest = argv[0], argv[1:]
    if command == "all":
        run_all(rest)
    elif command in COMMANDS:
        _entry(command)(rest)
    else:
        sys.stderr.write(f"unknown command: {command}\n\n{USAGE}")
        raise SystemExit(2)
