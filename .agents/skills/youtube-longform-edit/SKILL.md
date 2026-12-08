---
name: youtube-longform-edit
description: >-
  Edits a long-form YouTube episode or section from a narration/voiceover
  track, presenter footage, and animation or B-roll clips, through to a
  QC'd MP4 with captions and Final Cut / Premiere files. Use when asked to cut,
  assemble, render, check or export an episode with cutmaster. Don't use for
  one-off clips, silence removal, or channel onboarding (use getting-started).
---
# Long-form YouTube edit (FFmpeg pipeline)

The editing commands come from the `cutmaster` package. If `python -m cutmaster --help` fails, install it in a virtual environment and keep it active: `git clone https://github.com/shiva-prakash-vm/cutmaster.git && cd cutmaster && python3 -m venv .venv && source .venv/bin/activate && pip install -e .`. FFmpeg must be on the `PATH`. Run the commands from the episode work folder; paths in the config resolve from the config file's folder.

Laws: story is king, audio leads and visuals follow, cuts stay invisible, and nothing is presented before it's verified.

## 0. Notes
Before anything else, read the episode notes: `python -m cutmaster notes list --config <config>` (or the `notes` file named in the config). They hold the lessons and preferences from earlier episodes. Apply them, and say which ones you applied.

## 1. Intake
1. Collect the brief, the script, the narration or VO, the presenter takes, and the animation or B-roll clips. Copy them from the folder the user names (local, synced drive, or uploaded files) into an episode work folder, e.g. `<episode>/src`.
2. Probe every file with ffprobe to get its resolution, fps, duration and audio. Use the native fps of the clips when the brief's fps would force conversion, and flag that choice.
3. List what's missing: numbered clips that aren't there, script lines with no audio, and duplicates. Ask before starting only when a gap changes the cut. Otherwise make a sensible choice and flag it. Never invent missing assets.

## 2. Master timeline
1. The narration is the master track. Never cut, retime, rewrite or regenerate it unless the brief says to.
2. Captions need a timed script, `alignment.json`, beside the config: `{"lines": [{"start": 0.3, "end": 2.7, "text": "Story comes first."}]}`, with times in seconds from the start of the narration. cutmaster does not transcribe. Use the one the user supplies (any transcription tool can export it), or write it from their script and their times. If there are no times, run `all` with `--no-captions`, and tell the user the SRT is missing. Never invent timings.
3. Write the edit list as a cutmaster config (start from `examples/config.example.json` in the cutmaster repository; its clips and cut times are placeholders) and check it with `python -m cutmaster edl --config <config>`: place each animation clip on its matching beat, in the brief's order, and fill the remaining time with presenter footage.

## 3. Presenter coverage
1. Tag each presenter take by camera family (front/side) and framing (wide/tight).
2. Adjacency rule: no two consecutive presenter shots may share both family and framing. This prevents jump cuts.
3. Change angle every 15–25 s on key points. Avoid takes with AI artifacts such as hand melt, eye redraws or freezes. Run freezedetect on the sources and the output.
4. For duplicate clips, keep the strongest one and flag what was dropped.

## 4. Animations and text
1. Keep the clips' own on-screen text. Let each text beat finish before cutting away, and hold the last clean frame if needed.
2. Don't fix wording baked into a clip unless it's unreadable. Note any typos for the user instead.
3. Use simple transitions only (cut or short dissolve), unless the brief asks for more.

## 5. Audio
1. Use no music or SFX unless they were supplied or requested.
2. Loudnorm to −14 LUFS integrated with a true peak of −1 dBTP or lower, and verify with a second measurement pass.

## 6. Render and QC
1. Render the master with `python -m cutmaster render --config <config>` using H.264, crf 18, yuv420p, +faststart, at the brief's resolution.
2. Generate an SRT from the timed script (`python -m cutmaster captions --config <config>`). Burn it in only if the brief asks for subtitles.
3. QC: run `python -m cutmaster qc --config <config>` (duration against the VO, freezedetect, loudness, black frames), then check stills at every cut and text beat.
4. Make a 720p review proxy (crf 26, aac 128k, under 200 MB) and share it with the reviewer (a person, or a review tool that can watch video). Verify every note on real frames before acting, because reviewers misread. Fix the issue and re-render as v2, v3, and so on, keeping the earlier versions.

## 7. Deliver
0. Write the FCPXML and Premiere XML with `python -m cutmaster export --config <config>` so the user can finish in Final Cut, Resolve or Premiere. Offer them alongside the MP4. Don't claim they have been opened in those apps.
1. If the master is over a size limit (chat, email or upload), make an upload encode: crf 19, -maxrate 8M -bufsize 16M, preset slow, copy the audio, +faststart.
2. Deliver the MP4, the SRT and an edit sheet. The sheet covers the timeline, the clip used per beat, decisions, dropped or duplicate clips, missing assets and baked-in typos.
3. After the user's review, record each lesson or preference with `python -m cutmaster notes add "..." --tag <topic> --config <config>`, so the next episode starts from it.
4. Offer to put the full master wherever the user keeps deliveries, such as their synced or cloud folder.
