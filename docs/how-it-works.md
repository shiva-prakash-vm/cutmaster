# How it works

cutmaster is five steps that share one JSON config, plus two helpers (`export` and `notes`). Each reads the files the one before it wrote, so you can run them one at a time or all at once with `python -m cutmaster all`.

```
narration + script ──► align ──► alignment.json ──► captions ──► episode.srt
presenter + graphics ─► edl ───► render ──► master / proxy / upload ──► qc
```

## The idea

A YouTube episode is usually a spoken track with pictures laid over it. cutmaster treats that track as the fixed clock: it is measured, never edited. Everything visual is placed against it.

## 1. `align`

Runs Whisper over the narration to get word timestamps, then maps each line of your script onto those words. Each line's start and end are snapped to the nearest speech onset and offset, so a cut lands on the breath rather than mid-word.

- Needs the optional `openai-whisper` package: `pip install -e ".[align]"`. The first run downloads a Whisper model. Without it, run `all --skip-align` to leave out the captions.
- Writes `build/alignment.json`.
- If you have no script, it falls back to Whisper's own segments.

## 2. `edl`

Turns your `cuts` into a checked edit list and prints it. It fails before any rendering if a rule is broken:

- **Adjacency.** Two presenter shots in a row may not share both camera family (front or side) and framing (wide or tight). See [Invisible cuts](#invisible-cuts).
- **Same source back to back**, or the same angle twice in a row.
- **Overlap.** A presenter clip's source range may not be used twice.
- **Joins.** A shot may not straddle a known join inside a source clip (`joins` in the clip config).
- **Overrun.** A cut may not run past the end of its source.
- **Animation hold.** If a graphic is shorter than its slot, its last good frame is held, but only up to `hold_max` seconds (default 1.6).
- **Unique animations.** Each graphic is used once unless `unique_animations` is `false`.

## 3. `render`

- Encodes each segment at the configured size (default 1920×1080, 24 fps). Presenter "tight" shots are a centre crop of 1.3×.
- Concatenates the segments, fades out the last one, and muxes in the untouched narration.
- Normalises loudness to `loudness_i` (default −14 LUFS, true peak −1 dBTP) with a two-pass `loudnorm`, then measures again to verify.
- Writes three files to `out/`:

| File | Settings |
| --- | --- |
| `<name>_master.mp4` | H.264 crf 18, AAC, `+faststart` |
| `<name>_proxy.mp4` | 1280×720, crf 26, AAC 128k, for quick review |
| `<name>_upload.mp4` | crf 19, max 8 Mbit/s, audio copied |

## 4. `captions`

Writes `out/<name>.srt` from the alignment. Long lines are split at sentence breaks, preferably on a pause in the narration, and wrapped to two lines of about 42 characters. It needs `alignment.json`; `all --skip-align` skips this step, with a warning, when the file is missing.

## 5. `qc`

Checks the finished master and exits non-zero if anything fails:

- Video duration matches the edit list and is not shorter than the narration.
- No unexpected frozen frames (`freezedetect`). A planned fade at the very end is ignored.
- No black frames longer than 0.2 s.
- Integrated loudness is within 0.7 LU of the target and the true peak is under the ceiling.

The report is written to `build/qc_report.json`.

## Helpers

- **`export`** writes the edit list as FCPXML and Premiere XML so you can finish by hand. `all` runs it after `captions`. See [export.md](export.md).
- **`notes`** records lessons in a Markdown file. `all` prints them before it starts and saves them in `build/run_report.json`. See [notes.md](notes.md).

## Invisible cuts

A jump cut happens when two shots of the same person look almost identical, so the picture seems to skip. cutmaster avoids it with one rule: tag each presenter clip with a camera `family` (`front` or `side`) and a `framing` (`wide` or `tight`), and never put two clips with the same pair next to each other.

| Previous shot | Next shot | Result |
| --- | --- | --- |
| front · wide | front · wide | Rejected |
| front · wide | side · wide | Allowed |
| front · wide | front · tight | Allowed |
| side · wide | side · tight | Allowed |

Graphics between presenter shots reset the rule, since the picture changes completely.

## Files and folders

| Path | Purpose |
| --- | --- |
| `build/` | Intermediate files: rendered segments, `alignment.json`, loudness, QC and run reports. Safe to delete. |
| `out/` | Final deliverables. |

Both folders are relative to the config file, and both are ignored by git.
