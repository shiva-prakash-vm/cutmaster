<h1 align="center">cutmaster</h1>

<p align="center">
  Turn a voiceover, presenter takes and graphics into a finished, checked YouTube episode.
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-blue.svg">
  <img alt="FFmpeg" src="https://img.shields.io/badge/FFmpeg-required-007808.svg">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#use-it-as-a-grok-bot">Use with Grok Bot</a> ·
  <a href="docs/how-it-works.md">Docs</a>
</p>

<p align="center">
  <img src=".github/assets/hero.png" width="820" alt="A macOS-style editing window: an uncut narration waveform as the clock, presenter and graphic clips on the video track, and short captions on the beat.">
</p>

## Why cutmaster

- **The narration is the clock.** It is never cut or retimed. Graphics and presenter shots are placed around it.
- **No jump cuts.** Every edit list is checked against one rule before anything renders.
- **Checked before you see it.** Duration, freezes, black frames and loudness are verified on the finished file.
- **Finish it in your editor.** The edit list exports to Final Cut Pro, DaVinci Resolve and Premiere Pro, with the narration on its own track.
- **It remembers.** Episode notes carry lessons into the next run.
- **Plain files.** A JSON config in; an MP4, a review proxy, an upload encode and an SRT out. It is FFmpeg underneath.

## Quick start

You need Python 3.10+ and [FFmpeg](https://ffmpeg.org/download.html) on your `PATH`.

```bash
# 1. Install
git clone https://github.com/shiva-prakash-vm/cutmaster.git && cd cutmaster
pip install -e .

# 2. Generate a tiny synthetic episode (made with FFmpeg, nothing to download)
python examples/make_demo.py

# 3. Run the whole pipeline
python -m cutmaster all --config examples/demo/config.json
```

Step 3 prints the demo's episode notes, then writes the master, proxy, upload encode, SRT and the Final Cut and Premiere files to `examples/demo/out/`, and ends with `QC passed`. To use your own footage, copy `examples/config.example.json` and point it at your files. See [Configuration](#configuration).

<p align="center">
  <img src=".github/assets/demo.gif" width="820" alt="An animated pass along the timeline: the playhead moves, a caption appears at each cut, and the delivery checks light up at the end.">
</p>

## How it works

<p align="center">
  <img src=".github/assets/pipeline.png" width="640" alt="Inputs (script, narration, presenter, graphics) flow through Align, Edit list, Render, Loudness and QC to the deliverables.">
</p>

Each step is one command, and `all` runs them in order.

1. **`align`** measures the narration with Whisper and maps each script line to word times.
2. **`edl`** places graphics on their beats, fills the rest with presenter shots, and checks the cut rules.
3. **`render`** encodes 1080p segments, joins them, mixes in the narration at −14 LUFS, and writes the master, a 720p proxy and an upload encode.
4. **`captions`** writes an SRT from the alignment.
5. **`qc`** checks duration, freezes, black frames and loudness, and fails loudly if anything is off.

Two more commands sit alongside. **`export`** writes the edit list as FCPXML and Premiere XML (`all` runs it before `qc`). **`notes`** keeps your lessons between episodes. Both are described below, and in more detail in [docs/how-it-works.md](docs/how-it-works.md).

### Export to a pro editor

```bash
python -m cutmaster export --config examples/demo/config.json   # --format fcpxml | premiere | all
```

This writes `<name>.fcpxml` (Final Cut Pro; DaVinci Resolve imports it too) and `<name>_premiere.xml` (Premiere Pro). Both hold the same timeline as the render: presenter and graphic clips cut to the frame, with the narration on its own audio track. Source files are referenced by path, so keep them where they are. Each file is read back and checked against the edit list before the command finishes. See [docs/export.md](docs/export.md).

### Episode notes

```bash
python -m cutmaster notes add "Hold wide shots a beat longer after a graphic" --tag pacing
python -m cutmaster notes list
```

Notes live in a plain Markdown file. Set `"notes": "episode_notes.md"` in the config and `all` prints them before it starts and records them in `build/run_report.json`. See [docs/notes.md](docs/notes.md).

## Invisible cuts

No two consecutive presenter shots may share both camera family (front or side) and framing (wide or tight). That is what keeps a join from jumping.

<p align="center">
  <img src=".github/assets/adjacency.png" width="640" alt="Left: two front-wide shots in a row, a jump cut. Right: front-wide, side-wide, then front-tight, which passes the rule.">
</p>

## Use it as a Grok Bot

`grok-bot/` holds a ready-made editor persona and two skills: one to onboard a channel, one to run the edit end to end.

1. Create a Grok Bot and paste in the persona from `grok-bot/profile.json`.
2. Add the skills in `grok-bot/skills/` (`getting-started` and `youtube-longform-edit`).
3. Make sure `cutmaster` is installed on the machine where the bot works.
4. Start a chat. The bot asks about your channel, then cuts episodes with the pipeline above.

Details: [docs/grok-bot.md](docs/grok-bot.md).

## Configuration

One JSON file describes an episode. The keys you will touch most:

| Key | Default | What it does |
| --- | --- | --- |
| `narration` | required | The master audio track. Never cut or retimed. |
| `script` | none | Plain text, one beat per line. Used for alignment and captions. |
| `clips` | required | Your source clips, each tagged `presenter` or `animation`. Presenter clips also get a `family` and `framing`. |
| `cuts` | required | The edit list: a start time, a clip, and an in-point for each cut. |
| `width`, `height`, `fps` | 1920, 1080, 24 | Output frame size and rate. |
| `loudness_i`, `loudness_tp` | −14, −1.0 | Target loudness (LUFS) and true-peak ceiling (dBTP). |
| `notes` | none | Markdown file of episode notes, printed at the start of `all`. |

Relative paths resolve from the folder that holds the config. Every key is documented in [docs/configuration.md](docs/configuration.md), and a full example is in [examples/config.example.json](examples/config.example.json).

## Requirements

- Python 3.10 or newer
- FFmpeg with `libx264`, `loudnorm`, `freezedetect` and `blackdetect` (a standard build has them)
- Optional, for `align` only: `pip install -e ".[align]"` to add [Whisper](https://github.com/openai/whisper)

The synthetic demo skips Whisper, so you can try everything else without it.

## Contributing

Issues and pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) covers setup and how to check a change in about ten seconds.

## License

[MIT](LICENSE) © 2026 Shiva Prakash V M
