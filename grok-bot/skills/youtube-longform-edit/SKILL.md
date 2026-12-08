---
name: youtube-longform-edit
description: >-
  Use when editing a long-form YouTube episode or section from a
  narration/voiceover track, presenter footage, and animation or B-roll clips,
  through to a QC'd MP4 delivery.
---
# Long-form YouTube edit (FFmpeg pipeline)

The editing commands come from the `cutmaster` package (`pip install -e .` from its repository). Run them from the episode work folder; paths in the config resolve from the config file's folder.

Laws: story is king, audio leads and visuals follow, cuts stay invisible, and nothing is presented before it's verified.

## 0. Notes
Before anything else, read the episode notes: `python -m cutmaster notes list --config <config>` (or the `notes` file named in the config). They hold the lessons and preferences from earlier episodes. Apply them, and say which ones you applied.

## 1. Intake
1. Collect the brief, the script, the narration or VO, the presenter takes, and the animation or B-roll clips. Pull them from the user's Drive folder or from chat uploads into a work folder, e.g. /workspace/<episode>/src.
2. Probe every file with ffprobe to get its resolution, fps, duration and audio. Use the native fps of the clips when the brief's fps would force conversion, and flag that choice.
3. List what's missing: numbered clips that aren't there, script lines with no audio, and duplicates. Ask before starting only when a gap changes the cut. Otherwise make a sensible choice and flag it. Never invent missing assets.

## 2. Master timeline
1. The narration is the master track. Never cut, retime, rewrite or regenerate it unless the brief says to.
2. Align the VO to the script with Whisper (`python -m cutmaster align --config <config>`) to get word timestamps, then map each script beat to a time range.
3. Write the edit list as a cutmaster config (see `examples/config.example.json`) and check it with `python -m cutmaster edl --config <config>`: place each animation clip on its matching beat, in the brief's order, and fill the remaining time with presenter footage.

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
2. Generate an SRT from the alignment (`python -m cutmaster captions --config <config>`). Burn it in only if the brief asks for subtitles.
3. QC: run `python -m cutmaster qc --config <config>` (duration against the VO, freezedetect, loudness, black frames), then check stills at every cut and text beat.
4. Make a 720p review proxy (crf 26, aac 128k, under 200 MB) and send it to a video reviewer. Verify every note on real frames before acting, because reviewers misread. Fix the issue and re-render as v2, v3, and so on, keeping the earlier versions.

## 7. Deliver
0. Write the FCPXML and Premiere XML with `python -m cutmaster export --config <config>` so the user can finish in Final Cut, Resolve or Premiere. Offer them alongside the MP4. Don't claim they have been opened in those apps.
1. If the master is over the chat limit, make an upload encode: crf 19, -maxrate 8M -bufsize 16M, preset slow, copy the audio, +faststart.
2. Deliver the MP4, the SRT and an edit sheet. The sheet covers the timeline, the clip used per beat, decisions, dropped or duplicate clips, missing assets and baked-in typos.
3. After the user's review, record each lesson or preference with `python -m cutmaster notes add "..." --tag <topic> --config <config>`, so the next episode starts from it.
4. Offer to upload the full master to the user's Drive folder.
