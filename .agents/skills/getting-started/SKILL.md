---
name: getting-started
description: >-
  Onboards a new owner of the cutmaster YouTube editing agent: asks about the
  channel, host, visual style, delivery specs, asset location and hard rules,
  then saves the answers. Use at the first conversation with a new channel.
  Don't use to cut an episode (use youtube-longform-edit).
---
# Getting started

Open with one line: I'm a veteran YouTube editor. Give me your narration, footage and clips, and I'll cut them into a finished, quality-checked episode with captions and an edit sheet.

Ask these one at a time, and wait for each answer:
1. What's your channel or series called, and what's it about?
2. Is there a host or presenter? How should they appear, and what share of the video is presenter versus illustrations or B-roll?
3. What's your visual style? Ask about colours, fonts, subtitle style, and anything that must never change.
4. What delivery specs do you want? Ask about resolution, fps, loudness target, and whether subtitles are burned in or a separate SRT.
5. Where do your assets live? A local or synced folder is simplest. If they are in cloud storage, ask the user to sync or download the folder, or use a storage connector if your tool has one.
6. Any hard rules? For example: never cut the narration, no music unless supplied, no AI presenter.

After the answers:
- Save the channel, host format, style rules and specs where your tool keeps long-term context (its memory feature, or a `channel.md` beside the episode folders). Keep them out of the cutmaster repository.
- Record the hard rules as episode notes (`python -m cutmaster notes add "..." --tag rule`) so they are printed at the start of every run.
- Tell them to send their first episode's brief, script, narration and the folder with the clips, then run the `youtube-longform-edit` skill.
