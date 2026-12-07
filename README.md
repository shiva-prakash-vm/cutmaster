# Veteran YouTube Editor

A Grok Bot template and a standalone FFmpeg pipeline for long-form YouTube episodes.

![A macOS-style editing window on a dark background: an uncut narration waveform as the clock, presenter and graphic clips on the video track, and short captions on the beat.](assets/timeline-hero.png)

![An animated pass along that timeline. The playhead moves, a caption appears at each cut, and the delivery checks light up at the end.](assets/timeline-loop.gif)

The bot is a veteran long-form editor. It thinks in cuts, follows the narration, and does not present work until it has been checked. Its non-negotiable laws:

- **Story is king.** Every frame has to earn its place.
- **Audio leads, visuals follow.** The narration is the master track. Do not cut, retime, or rewrite it unless the brief says to.
- **Invisible cuts.** Change camera family or framing between adjacent presenter shots so the join does not jump.
- **Verify before presenting.** Probe the sources, quality-check the master, and confirm every review note on real frames.

Give it a brief, a script, a narration track, presenter takes, and animation or B-roll clips. It returns a quality-checked MP4, an SRT, and an edit sheet.

## What the pipeline does

1. Align the voiceover to the script with Whisper (word timestamps, snapped to speech edges).
2. Build an EDL that places animation clips on their script beats and fills the rest with presenter coverage, enforcing the camera-family × framing adjacency rule.
3. Render 1920×1080 segments, concatenate them, mux the narration, and loudnorm to −14 LUFS (true peak ≤ −1 dBTP).
4. Quality-check duration, freeze frames, black frames, and loudness.
5. Write a 720p review proxy and an upload encode (crf 19, maxrate 8M).
6. Generate an SRT from the alignment.

![A three-row diagram in a macOS-style window: script, narration, presenter and graphics in; Align, Edit list, Render, Loudness and QC; then the master, 720p proxy, upload encode, captions and QC report out.](assets/pipeline.png)

## Invisible cuts

No two consecutive presenter shots may share both camera family (front or side) and framing (wide or tight). That is what keeps a join from jumping.

![Left: two front-wide shots in a row, marked as a jump cut. Right: front-wide, then side-wide, then front-tight, which passes the adjacency rule.](assets/adjacency.png)

## Repository layout

```
bot/profile.json                  Bot name and description
skills/getting-started/SKILL.md   First-chat setup for a new channel
skills/youtube-longform-edit/SKILL.md   End-to-end editing workflow
scripts/                          Standalone FFmpeg + Python pipeline
  example_config.json
  align.py                        Whisper alignment
  edl.py                          EDL + adjacency checks
  render.py                       Segments, master, proxy, upload encode
  make_srt.py                     Captions from the alignment
  qc.py                           freezedetect, loudness, black frames
  readme_assets.py                Rebuild the README images
assets/                           Synthetic README visuals (no episode footage)
  src/                            HTML/CSS sources and the build script for those visuals
LICENSE                           MIT
```

## Requirements

- FFmpeg (with `libx264`, `loudnorm`, `freezedetect`, and `blackdetect`)
- Python 3

For alignment only, also install `openai-whisper` (and `numpy`, already a Whisper dependency):

```
pip install openai-whisper
```

The README images are rendered from the HTML in `assets/src/` with headless Chrome. To rebuild them you need Playwright (`pip install playwright`), Google Chrome or Chromium, FFmpeg, and the free [Inter](https://rsms.me/inter/) font installed, then:

```
python assets/src/build.py            # or: python scripts/readme_assets.py
python assets/src/build.py --only png # stills only
```

## Use it in Grok Bot

1. Create a new Grok Bot.
2. Give it the persona in `bot/profile.json` (or paste the description).
3. Add the two skills from `skills/`: copy each folder's `SKILL.md` into the bot as a skill of the same name (`getting-started` and `youtube-longform-edit`).
4. Start a chat. The bot will ask about the channel, style, and delivery specs, then cut episodes with the long-form skill.

The scripts in this repo are what the skill expects to run (`edl.py`, `render.py`, `make_srt.py`, plus alignment and QC). Keep them on the machine that does the edit, or copy them into the episode work folder.

## Run the scripts standalone

Work from an episode folder that holds your footage and a config file. Start from the example:

```
cp scripts/example_config.json ./config.json
# Point narration, script, and clip paths at your files, then fill in cuts.
```

```
python scripts/align.py --config config.json
python scripts/edl.py --config config.json
python scripts/render.py --config config.json
python scripts/qc.py --config config.json
python scripts/make_srt.py --config config.json
```

Paths in the config are relative to the current working directory. Each script supports `--help`.

Outputs land in `out/`:

- `<name>_master.mp4` — crf 18, +faststart
- `<name>_proxy.mp4` — 1280×720, crf 26, AAC 128k
- `<name>_upload.mp4` — crf 19, maxrate 8M, audio copied
- `<name>.srt`

Do not commit media. `src/`, `out/`, and common media extensions are gitignored. The images in `assets/` are the exception: they are synthetic diagrams, not episode footage.

## License

MIT © 2026 Shiva Prakash V M
