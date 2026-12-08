# Use it as a Grok Bot

This is the Grok Bot setup. For Claude Code, Codex and Antigravity, see [agents.md](agents.md).

`grok-bot/` is a template for a Grok Bot that edits long-form YouTube episodes. The bot handles the conversation and the judgement calls. cutmaster does the cutting.

## What is in the template

| File | Purpose |
| --- | --- |
| `grok-bot/profile.json` | The bot's name and persona: a veteran long-form editor. |
| `.agents/skills/getting-started/SKILL.md` | First chat with a new owner. Asks about the channel, host, style, delivery specs and hard rules, then saves the answers. |
| `.agents/skills/youtube-longform-edit/SKILL.md` | The full workflow: intake, master timeline, presenter coverage, animations, audio, render and QC, delivery. |

The skills are shared with Claude Code, Codex and Antigravity, so they live in one place, `.agents/skills/`, not in `grok-bot/`. See [agents.md](agents.md).

The persona holds four laws:

- **Story is king.** Every frame has to earn its place.
- **Audio leads, visuals follow.** The narration is the master track.
- **Invisible cuts.** Change camera family or framing between adjacent presenter shots.
- **Verify before presenting.** Probe the sources, run QC, and check every review note on real frames.

## Set it up

1. Create a new Grok Bot.
2. Paste the `description` from `grok-bot/profile.json` as the bot's persona.
3. Add each skill by copying the `SKILL.md` from `.agents/skills/<name>/` into the bot as a skill of the same name.
4. Put cutmaster where the bot works. On that machine:

   ```
   git clone https://github.com/shiva-prakash-vm/cutmaster.git
   cd cutmaster
   python3 -m venv .venv            # Windows: py -m venv .venv
   source .venv/bin/activate        # Windows: .\.venv\Scripts\activate
   pip install -e ".[align]"
   ```

   You also need FFmpeg on the `PATH`.
5. Start a chat. The bot runs `getting-started` first, then `youtube-longform-edit` for each episode.

## What the bot runs

The skill calls the same commands you would:

```
python -m cutmaster edl      --config episode/config.json
python -m cutmaster render   --config episode/config.json
python -m cutmaster captions --config episode/config.json
python -m cutmaster export  --config episode/config.json
python -m cutmaster qc       --config episode/config.json
```

Before the first step it reads the episode notes (`python -m cutmaster notes list`), and after a review it records new lessons with `notes add`. It builds `config.json` from your brief, script, narration and clips, so you do not write it by hand.

## Making it yours

The skills are plain Markdown. Edit the persona, the intake questions or the delivery specs to fit your channel. Keep any channel-specific details in the bot's memory, not in this repository.
