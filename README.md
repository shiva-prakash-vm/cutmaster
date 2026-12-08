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
  <a href="#what-makes-cutmaster-different">What makes it different</a> ·
  <a href="#how-it-compares">Compare</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-works">How it works</a> ·
  <a href="#use-it-as-a-grok-bot">Use with Grok Bot</a> ·
  <a href="docs/how-it-works.md">Docs</a>
</p>

<p align="center">
  <img src=".github/assets/hero.png" width="820" alt="A macOS-style editing window: an uncut narration waveform as the clock, presenter and graphic clips on the video track, and short captions on the beat.">
</p>

## What makes cutmaster different

Tools such as auto-editor remove silent parts from a recording. cutmaster works on a different job: a **finished voiceover**, presenter takes and graphics, assembled into one long-form episode. Two things set it apart.

1. **The narration is never touched.** The voiceover is the fixed timeline. cutmaster measures it with Whisper to get word times, then places presenter shots and graphics around it. In the rendered master, the narration is the only audio.
2. **Jump cuts are rejected before anything renders.** Each presenter clip is tagged with a camera family (front or side) and a framing (wide or tight). If two presenter shots in a row share both, the edit list fails and names the cut. [See the rule](#invisible-cuts).

Two other features are useful, but not unique:

- **Pro-editor export.** `export` writes the edit list as FCPXML (Final Cut Pro, DaVinci Resolve) and Premiere XML. Other tools, including auto-editor and MakeMyClip Editor, export to those editors too.
- **Episode notes.** `notes` keeps lessons in a Markdown file that the next run prints first. video-editor-skills has a similar idea: feedback is added as lessons to `CLAUDE.md`.

## Pros

- **Predictable inputs and outputs.** One JSON config in; master, 720p review proxy, upload encode, SRT and the editor files out.
- **Checked before you see it.** QC verifies duration against the narration, freezes, black frames, loudness (−14 LUFS) and true peak, and exits non-zero if anything fails.
- **Cut to the frame.** The exports place each clip at the same frame as the render, and each file is read back and checked against the edit list.
- **Try it without media.** The demo generates its own test footage with FFmpeg, so the whole pipeline runs in about ten seconds with nothing to download.
- **Works with or without a bot.** The CLI is a normal tool. The `grok-bot/` folder adds a ready-made editor persona and two skills.
- **Small and local.** Python standard library plus FFmpeg. Whisper is optional. No network calls.

## How it compares

Checked on 8 December 2026 against each project's README.

| | Fixed narration kept intact | Script / word alignment | Hard jump-cut adjacency rule | Loudness −14 LUFS | Freeze / black QC | SRT captions | Pro-editor export | Episode notes | Grok Bot skill | Demo without media |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| **cutmaster** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| [auto-editor](https://github.com/WyattBlue/auto-editor) | ❌ | ○ | ○ | ○ | ○ | ○ | ✅ | ○ | ○ | ○ |
| [MakeMyClip Editor](https://github.com/MakeMyClip/editor) | ○ | ➖ | ○ | ✅ | ○ | ✅ | ✅ | ○ | ○ | ○ |
| [Kinocut](https://github.com/KyaniteLabs/kinocut) | ○ | ○ | ○ | ✅ | ➖ | ➖ | ○ | ○ | ○ | ○ |
| [video-editor-skills](https://github.com/appariciojunior/video-editor-skills) | ○ | ➖ | ○ | ➖ | ○ | ○ | ➖ | ✅ | ○ | ○ |
| [VibeTube](https://github.com/mutonby/vibetube) | ○ | ➖ | ○ | ○ | ○ | ✅ | ○ | ➖ | ○ | ○ |
| [FireRed-OpenStoryline](https://github.com/FireRedTeam/FireRed-OpenStoryline) | ❌ | ➖ | ○ | ○ | ○ | ○ | ○ | ○ | ○ | ○ |

✅ stated &nbsp;&nbsp; ➖ partly, or in a different form &nbsp;&nbsp; ❌ its stated purpose is the opposite &nbsp;&nbsp; ○ not stated in the README

"Not stated" does not mean a feature is missing. It means that README does not mention it. Sources for every cell, and what "partly" means, are in [docs/comparison.md](docs/comparison.md).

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
