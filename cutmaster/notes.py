"""Episode notes: a plain Markdown file of lessons, feedback and preferences.

The file is the memory between episodes. Add a line after a review, and the
next `all` run prints it so an editor, or an AI agent, can apply it.

    python -m cutmaster notes add "Hold wide shots 2s longer after a graphic" --tag pacing
    python -m cutmaster notes list

Each note is one Markdown list item:

    - 2026-12-08 [pacing] Hold wide shots 2s longer after a graphic.

Anything else in the file (headings, free text) is kept as written and ignored
by `list`. Nothing here touches the network.
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
from pathlib import Path
from typing import Any

from .common import load_config, resolve_path

DEFAULT_FILE = "episode_notes.md"
HEADER = "# Episode notes\n\nLessons, feedback and preferences. Newest last.\n\n"
ENTRY = re.compile(r"^- (\d{4}-\d{2}-\d{2}) (?:\[([\w-]+)\] )?(.*\S)\s*$")


def notes_path(cfg: dict[str, Any] | None, override: str | None = None) -> Path:
    """The notes file: --file, else the config's `notes` key, else ./episode_notes.md."""
    if override:
        return Path(override).expanduser().resolve()
    if cfg and cfg.get("notes"):
        return resolve_path(cfg["notes"])
    return (Path.cwd() / DEFAULT_FILE).resolve()


def read_notes(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        match = ENTRY.match(line)
        if match:
            out.append({"date": match.group(1), "tag": match.group(2) or "", "text": match.group(3)})
    return out


def format_note(note: dict[str, str]) -> str:
    tag = f"[{note['tag']}] " if note["tag"] else ""
    return f"- {note['date']} {tag}{note['text']}"


def add_note(path: Path, text: str, tag: str = "", date: str | None = None) -> dict[str, str]:
    text = " ".join(text.split())
    if not text:
        raise SystemExit("note text is empty")
    note = {"date": date or dt.date.today().isoformat(), "tag": tag, "text": text}
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = path.read_text(encoding="utf-8") if path.exists() else HEADER
    if existing and not existing.endswith("\n"):
        existing += "\n"
    path.write_text(existing + format_note(note) + "\n", encoding="utf-8")
    return note


def select(notes: list[dict[str, str]], tag: str | None = None, last: int | None = None) -> list[dict[str, str]]:
    if tag:
        notes = [n for n in notes if n["tag"] == tag]
    if last:
        notes = notes[-last:]
    return notes


def print_notes(path: Path, notes: list[dict[str, str]]) -> None:
    print(f"Notes: {path} ({len(notes)})")
    for note in notes:
        print("  " + format_note(note)[2:])


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m cutmaster notes",
        description="Keep episode notes in a Markdown file so the next episode starts smarter.",
    )
    sub = parser.add_subparsers(dest="action", required=True)

    def common(p: argparse.ArgumentParser) -> None:
        p.add_argument("--file", help=f"Notes file (default: the config's `notes` key, else ./{DEFAULT_FILE})")
        p.add_argument("--config", help="Episode config; its `notes` key names the file")

    add = sub.add_parser("add", help="Append a note")
    add.add_argument("text", help="The note, in plain words")
    add.add_argument("--tag", default="", help="Optional one-word label, for example pacing, audio, captions")
    add.add_argument("--date", help="Date as YYYY-MM-DD (default: today)")
    common(add)

    lst = sub.add_parser("list", help="Print the notes")
    lst.add_argument("--tag", help="Only notes with this tag")
    lst.add_argument("--last", type=int, help="Only the most recent N notes")
    common(lst)

    args = parser.parse_args(argv)
    if getattr(args, "tag", None) and not re.fullmatch(r"[\w-]+", args.tag):
        raise SystemExit("--tag must be a single word (letters, digits, - or _)")
    if args.action == "add" and args.date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
        raise SystemExit("--date must look like 2026-12-08")
    cfg = load_config(args.config) if args.config else None
    path = notes_path(cfg, args.file)

    if args.action == "add":
        note = add_note(path, args.text, args.tag, args.date)
        print(f"added to {path}: {format_note(note)[2:]}")
    else:
        notes = select(read_notes(path), args.tag, args.last)
        if not notes:
            print(f"No notes yet in {path}.")
        else:
            print_notes(path, notes)
