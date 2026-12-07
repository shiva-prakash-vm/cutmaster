"""Command line entry point: ``python -m cutmaster <command>``."""

from __future__ import annotations

import argparse
import importlib
import sys
from typing import Callable

from . import __version__
from .common import alignment_path, load_config

# command -> (module, one-line help)
COMMANDS: dict[str, tuple[str, str]] = {
    "align": ("align", "Align the narration to the script with Whisper (writes alignment.json)"),
    "edl": ("edl", "Validate the edit list and enforce the adjacency rule"),
    "render": ("render", "Render segments, then write the master, proxy and upload encode"),
    "captions": ("captions", "Write an SRT from the alignment"),
    "qc": ("qc", "Check the master: duration, freezes, black frames, loudness"),
}

USAGE = """\
usage: python -m cutmaster <command> --config CONFIG [options]

Turn a voiceover, presenter takes and graphics into a finished, checked YouTube episode.

commands:
  align      {align}
  edl        {edl}
  render     {render}
  captions   {captions}
  qc         {qc}
  all        Run the whole pipeline in order: align, edl, render, captions, qc

Run `python -m cutmaster <command> --help` for the options of one command.
""".format(**{k: v[1] for k, v in COMMANDS.items()})


def _entry(command: str) -> Callable[[list[str] | None], None]:
    module = importlib.import_module(f".{COMMANDS[command][0]}", __package__)
    return module.main


def run_all(argv: list[str]) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m cutmaster all",
        description="Run align, edl, render, captions and qc in order. Stops at the first failure.",
    )
    parser.add_argument("--config", required=True, help="Path to the episode JSON config")
    parser.add_argument(
        "--realign",
        action="store_true",
        help="Run Whisper even if alignment.json already exists (it is reused by default)",
    )
    parser.add_argument("--skip-align", action="store_true", help="Never run alignment; alignment.json must exist")
    parser.add_argument("--jobs", type=int, default=4, help="Parallel segment encodes (default: 4)")
    parser.add_argument("--skip-proxy", action="store_true", help="Do not write the 720p review proxy")
    parser.add_argument("--skip-upload", action="store_true", help="Do not write the upload encode")
    args = parser.parse_args(argv)

    cfg = load_config(args.config)
    have_alignment = alignment_path(cfg).exists()
    steps: list[tuple[str, list[str]]] = []
    base = ["--config", args.config]
    if args.realign or (not args.skip_align and not have_alignment):
        steps.append(("align", base))
    elif not have_alignment:
        raise SystemExit(f"--skip-align was given but {alignment_path(cfg)} does not exist")
    steps.append(("edl", base))
    render_args = base + ["--jobs", str(args.jobs)]
    if args.skip_proxy:
        render_args.append("--skip-proxy")
    if args.skip_upload:
        render_args.append("--skip-upload")
    steps.append(("render", render_args))
    steps.append(("captions", base))
    steps.append(("qc", base))

    for number, (command, command_args) in enumerate(steps, 1):
        print(f"\n[{number}/{len(steps)}] {command}")
        _entry(command)(command_args)
    print("\nDone.")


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
