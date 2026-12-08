<p align="center">
  <img src=".github/assets/logo.png" width="88" alt="cutmaster logo">
</p>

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
  <a href="#use-it-with-an-ai-agent">Use with an AI agent</a> ·
  <a href="docs/how-it-works.md">Docs</a>
</p>

<p align="center">
  <img src=".github/assets/hero.png" width="820" alt="A macOS-style editing window: an uncut narration waveform as the clock, presenter and graphic clips on the video track, and short captions on the beat.">
</p>

## What makes cutmaster different

Some tools, such as silence cutters, remove silent parts from a recording. cutmaster works on a different job: a **finished voiceover**, presenter takes and graphics, assembled into one long-form episode. Two things set it apart.

1. **The narration is never touched.** The voiceover is the fixed timeline. cutmaster places presenter shots and graphics around it. In the rendered master, the narration is the only audio.
2. **Jump cuts are rejected before anything renders.** Each presenter clip is tagged with a camera family (front or side) and a framing (wide or tight). If two presenter shots in a row share both, the edit list fails and names the cut. [See the rule](#invisible-cuts).

Two other add-on features:

- **Pro-editor export.** `export` writes the edit list as FCPXML (Final Cut Pro, DaVinci Resolve) and Premiere XML.
- **Episode notes.** `notes` keeps lessons in a Markdown file that the next run prints first.

## How it compares

Checked on 8 December 2026 against each project's README.

| | Fixed narration kept intact | Script / word alignment | Hard jump-cut adjacency rule | Loudness −14 LUFS | Freeze / black QC | SRT captions | Pro-editor export | Episode notes | Skills for 3 agents | Demo without media |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| **cutmaster** | ✅ | ➖ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| Silence cutter | ❌ | ○ | ○ | ○ | ○ | ○ | ✅ | ○ | ○ | ○ |
| Transcript editor | ○ | ➖ | ○ | ✅ | ○ | ✅ | ✅ | ○ | ➖ | ○ |
| Agent toolkit | ○ | ○ | ○ | ✅ | ➖ | ➖ | ○ | ○ | ➖ | ○ |
| Editor skills | ○ | ➖ | ○ | ➖ | ○ | ○ | ➖ | ✅ | ➖ | ○ |
| Screen recorder | ○ | ➖ | ○ | ○ | ○ | ✅ | ○ | ➖ | ○ | ○ |
| AI video agent | ❌ | ➖ | ○ | ○ | ○ | ○ | ○ | ○ | ➖ | ○ |

✅ stated &nbsp;&nbsp; ➖ partly, or in a different form &nbsp;&nbsp; ❌ its stated purpose is the opposite &nbsp;&nbsp; ○ not stated in the README

cutmaster's ➖ for alignment is because it uses word or line times that you supply in `alignment.json`; it does not transcribe. "Not stated" does not mean a feature is missing. It means that README does not mention it. Sources for every cell, and what "partly" means, are in [docs/comparison.md](docs/comparison.md).

## Quick start

You need Python 3.10+ and [FFmpeg](https://ffmpeg.org/download.html) on your `PATH`.

```bash
# 1. Install, in a virtual environment (required on current Debian, Ubuntu and macOS Python)
git clone https://github.com/shiva-prakash-vm/cutmaster.git && cd cutmaster
python3 -m venv .venv            # Windows: py -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\activate
pip install -e .

# 2. Generate a tiny synthetic episode (made with FFmpeg, nothing to download)
python examples/make_demo.py

# 3. Run the whole pipeline
python -m cutmaster all --config examples/demo/config.json
```

Once the environment is active, your prompt shows `(.venv)` and `python` and `pip` work as written below. In a new terminal, run the `source` line again before using cutmaster.

Step 3 lets you try the whole pipeline with no media of your own. It prints the demo's episode notes, then writes the master, proxy, upload encode, SRT and the Final Cut and Premiere files to `examples/demo/out/`, and ends with `QC passed`. To use your own footage, see [Use your own footage](#use-your-own-footage).

<p align="center">
  <img src=".github/assets/demo.gif" width="820" alt="An animated pass along the timeline: the playhead moves, a caption appears at each cut, and the delivery checks light up at the end.">
</p>

## Use your own footage

Run these from the `cutmaster` folder, with the virtual environment active.

1. **Make a folder for the episode** and start from the example config. The example is a starting point: its clip names, paths and cut times are placeholders.

   ```bash
   mkdir -p my-episode/src
   cp examples/config.example.json my-episode/config.json
   ```

2. **Put your media in `my-episode/src/`**: the finished voiceover as `narration.wav` (any format FFmpeg reads works, if you change the path), your presenter takes and your graphics. For captions, also write `my-episode/alignment.json`: your script as timed lines, `{"lines": [{"start": 0.3, "end": 2.7, "text": "Story comes first."}]}`, with times in seconds. Any transcription tool can produce it, or you can write it by hand. The format is in [docs/alignment.md](docs/alignment.md).

3. **Edit `my-episode/config.json`.** You must rewrite two parts for your footage:
   - `clips`: one entry per file, with its `path` and `kind` (`presenter` or `animation`). Presenter clips also need a `family` (`front` or `side`) and `framing` (`wide` or `tight`).
   - `cuts`: the edit list. Each cut gives a start time `t` in seconds, the `clip` to show, and `src_in`, where to start inside that clip.

   Then set `end` to the narration length in seconds: `ffprobe -v error -show_entries format=duration -of csv=p=0 my-episode/src/narration.wav`. Every key is explained in [docs/configuration.md](docs/configuration.md).

4. **Check the edit list** before rendering. It names missing files, cuts that run past a clip's end, and back-to-back shots that would jump:

   ```bash
   python -m cutmaster edl --config my-episode/config.json
   ```

5. **Run the pipeline.**

   ```bash
   python -m cutmaster all --config my-episode/config.json
   ```

   Captions need `alignment.json`. If it is missing, `all` stops before doing any work and shows the format. Add the file, or add `--no-captions` to run every other step without the SRT.

   Results land in `my-episode/out/`. Your episode's notes go in `my-episode/episode_notes.md` (see [Episode notes](#episode-notes)).

## How it works

<p align="center">
  <img src=".github/assets/pipeline.png" width="640" alt="Inputs (timed script, narration, presenter, graphics) flow through Timings, Edit list, Render, Loudness and QC to the deliverables.">
</p>

Each step is one command, and `all` runs them in order.

1. **`edl`** places graphics on their beats, fills the rest with presenter shots, and checks the cut rules.
2. **`render`** encodes the segments at the config's frame size (1080p by default), joins them, mixes in the narration at −14 LUFS, and writes the master, an upload encode and a 720p review proxy.
3. **`captions`** writes an SRT from your timed script, `alignment.json` ([format](docs/alignment.md)).
4. **`qc`** checks the finished master before you see it: duration against the narration, freezes, black frames, loudness and true peak. It exits non-zero if anything fails.

Two more commands sit alongside. **`export`** writes the edit list as FCPXML and Premiere XML (`all` runs it before `qc`). **`notes`** keeps your lessons between episodes. Both are described below, and in more detail in [docs/how-it-works.md](docs/how-it-works.md).

### Export to a pro editor

```bash
python -m cutmaster export --config examples/demo/config.json   # --format fcpxml | premiere | all
```

This writes `<name>.fcpxml` (Final Cut Pro; DaVinci Resolve imports it too) and `<name>_premiere.xml` (Premiere Pro). Both hold the same timeline as the render: presenter and graphic clips cut to the frame, with the narration on its own audio track. Source files are referenced by path, so keep them where they are. Each file is read back and checked against the edit list before the command finishes. See [docs/export.md](docs/export.md).

### Episode notes

```bash
python -m cutmaster notes list --config examples/demo/config.json                 # the demo's three notes
python -m cutmaster notes add "Hold wide shots a beat longer after a graphic" --tag pacing --config my-episode/config.json
```

Always pass `--config`: notes live in the file named by the config's `notes` key. Without it, they go to `episode_notes.md` in the current folder. Set `"notes": "episode_notes.md"` in the config and `all` prints them before it starts and records them in `build/run_report.json`. See [docs/notes.md](docs/notes.md).

## Invisible cuts

No two consecutive presenter shots may share both camera family (front or side) and framing (wide or tight). That is what keeps a join from jumping.

<p align="center">
  <img src=".github/assets/adjacency.png" width="640" alt="Left: two front-wide shots in a row, a jump cut. Right: front-wide, side-wide, then front-tight, which passes the rule.">
</p>

## Use it with an AI agent

The CLI is a normal command-line tool, so you can use cutmaster without any agent. If you want an agent to run it, this repository carries the instructions: an [`AGENTS.md`](AGENTS.md) with the editor persona and rules, and two skills, one to onboard a channel and one to run the edit end to end. The same skills work in **Claude Code**, **Codex** and **Grok Bot**. They live once, in `.agents/skills/`, in the open Agent Skills format.

| Tool | Setup | Then |
| --- | --- | --- |
| Claude Code | Open the repository. `CLAUDE.md` imports `AGENTS.md`, and `.claude/skills/` links to the skills. | Run `/youtube-longform-edit`. |
| Codex | Open the repository. It reads `AGENTS.md` and `.agents/skills/`. | Type `$youtube-longform-edit`. |
| Grok Bot | Paste the persona from `grok-bot/profile.json` and add the two skills. | Start a chat. |

Install cutmaster where the agent works (the [Quick start](#quick-start) steps, plus FFmpeg). To use the skills from another folder, run `python scripts/install_skills.py --tool claude` (or `--tool codex`, `--tool all`). The agent reads the episode notes first, keeps the narration intact, applies the adjacency rule, and does not hand over a render until QC passes.

Details: [docs/agents.md](docs/agents.md) and [docs/grok-bot.md](docs/grok-bot.md).

## Configuration

One JSON file describes an episode. From it, cutmaster writes the master, a 720p review proxy, an upload encode, an SRT, and the Final Cut and Premiere files. The keys you will touch most:

| Key | Default | What it does |
| --- | --- | --- |
| `narration` | required | The master audio track. Never cut or retimed. |
| `alignment` | `alignment.json` | The timed script, used for captions. See [docs/alignment.md](docs/alignment.md). |
| `clips` | required | Your source clips, each tagged `presenter` or `animation`. Presenter clips also get a `family` and `framing`. |
| `cuts` | required | The edit list: a start time, a clip, and an in-point for each cut. |
| `width`, `height`, `fps` | 1920, 1080, 24 | Output frame size and rate. |
| `loudness_i`, `loudness_tp` | −14, −1.0 | Target loudness (LUFS) and true-peak ceiling (dBTP). |
| `notes` | none | Markdown file of episode notes, printed at the start of `all`. |

Relative paths resolve from the folder that holds the config. Every key is documented in [docs/configuration.md](docs/configuration.md). [examples/config.example.json](examples/config.example.json) is a starter: replace its clips and cut times with your own (see [Use your own footage](#use-your-own-footage)), and [examples/demo/config.json](examples/demo/config.json) is a complete working one.

## Requirements

The pipeline uses the Python standard library and FFmpeg and runs locally. It makes no network calls.

- Python 3.10 or newer
- FFmpeg with `libx264`, `loudnorm`, `freezedetect` and `blackdetect` (a standard build has them)

Captions need a timed script, `alignment.json`, that you supply; cutmaster does not transcribe audio. The synthetic demo includes one written by hand, and `all --no-captions` runs everything else without it.

## Contributing

Issues and pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) covers setup and how to check a change in about ten seconds.

## License

[MIT](LICENSE) © 2026 Shiva Prakash V M
