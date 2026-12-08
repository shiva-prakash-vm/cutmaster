# Episode notes

Notes are how an episode teaches the next one. Record what a reviewer said, what you would change, and what you prefer. The next run prints them first, so whoever edits, whether a person or an AI agent, starts from them.

## Use

```
python -m cutmaster notes add "Hold wide shots a beat longer after a graphic" --tag pacing --config my-episode/config.json
python -m cutmaster notes add "Loudness felt low on phones" --config my-episode/config.json
python -m cutmaster notes list --config my-episode/config.json
python -m cutmaster notes list --tag pacing --config my-episode/config.json
python -m cutmaster notes list --last 3 --config my-episode/config.json
```

Which file is used, in order:

1. `--file path/to/notes.md`
2. the `notes` key in the config, via `--config` or in an `all` run
3. `episode_notes.md` in the current folder

Pass `--config` so notes go in the episode's own file. Without it, they land in `episode_notes.md` wherever you run the command.

Relative paths in the config resolve from the config's folder, as for every other path.

## Format

A note is one Markdown list item with a date and an optional one-word tag:

```
# Episode notes

- 2026-12-01 [pacing] Hold the first wide shot a beat longer before the first graphic.
- 2026-12-04 [captions] Captions read best at two lines of 42 characters or fewer.
```

You can edit the file by hand. Headings and free text are kept as they are and ignored by `list`. Notes are added at the end, so the newest is last.

## In a run

Set the key in the config:

```json
{ "notes": "episode_notes.md" }
```

Then `python -m cutmaster all` prints the notes before the first step, followed by a reminder to apply them. The same notes are written to `build/run_report.json` with the step results, the output files and the QC outcome, so an agent can read them from one place.

cutmaster does not interpret the notes or change the edit because of them. They are for the editor to apply. Notes are plain text on your disk, and nothing is sent anywhere.

## Good notes

- Say what to do next time: "Hold wide shots a beat longer", not "pacing was off".
- Keep channel-wide preferences and per-episode lessons in the same file; tags tell them apart.
- Add a note right after a review, while the feedback is fresh.
