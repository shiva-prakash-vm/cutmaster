# Comparison with similar projects

This page backs up the table in the [README](../README.md#how-it-compares). It lists what each project's README said on **8 December 2026**, with a quote or a pointer for every cell. The READMEs are the only source. We did not read the source code or the documentation of the other projects.

**Symbols.** ✅ stated &nbsp;&nbsp; ➖ partly, or in a different form &nbsp;&nbsp; ❌ its stated purpose is the opposite &nbsp;&nbsp; ○ not stated in the README

"Script / word alignment" means the tool itself gets word or line times for the narration. cutmaster takes them from a file you supply (`alignment.json`) and does not transcribe, so it gets ➖.

"Skills for 3 agents" means the same skills are documented for Claude Code, Codex and Grok Bot. A project with skills for one of them gets ➖.

"Not stated" means the README does not mention the feature. The project may still have it in its code or docs.

**Labels.** The other projects are named by their use case, not by their name:

| Label | Use case |
| --- | --- |
| Silence cutter | Removes silent or motionless parts of a recording automatically. |
| Transcript editor | Edits talking-head recordings by their transcript: silences, retakes, captions. |
| Agent toolkit | A set of guarded video-editing tools for AI agents. |
| Editor skills | Skills that teach a coding agent to edit in a desktop editor. |
| Screen recorder | Records screen and webcam, then has an agent edit and publish the result. |
| AI video agent | Builds storylines and narration from clips through a conversation. |

## cutmaster

Every cutmaster cell refers to this repository:

| Feature | Status | Where |
| --- | --- | --- |
| Fixed narration kept intact | ✅ | `render.py` muxes the narration as the only audio; the narration is never cut or retimed. |
| Script / word alignment | ➖ | cutmaster does not align or transcribe. `captions` reads timed script lines from an `alignment.json` that you supply (see `docs/alignment.md`); the demo's is written by hand. |
| Hard jump-cut adjacency rule | ✅ | `edl` rejects two presenter shots in a row that share camera family and framing. |
| Loudness −14 LUFS | ✅ | Two-pass `loudnorm` to `loudness_i` (default −14), verified afterwards. |
| Freeze / black QC | ✅ | `qc` runs `freezedetect` and `blackdetect`. |
| SRT captions | ✅ | `captions` writes an SRT from the supplied `alignment.json`. |
| Pro-editor export | ✅ | `export` writes FCPXML 1.9 and Premiere XML (xmeml 4). |
| Episode notes | ✅ | `notes add` and `notes list`; `all` prints the notes first. |
| Skills for 3 agents | ✅ | The same two skills in `.agents/skills/` serve Claude Code, Codex and Grok Bot. `.claude/skills/` links to them, `AGENTS.md` holds the rules, `grok-bot/profile.json` the persona. See `docs/agents.md`. Claude Code and Codex discovery was checked with their CLIs; Grok Bot was not run here. |
| Demo without media | ✅ | `examples/make_demo.py` generates its inputs with FFmpeg. |

## Silence cutter

| Feature | Status | Evidence from its README |
| --- | --- | --- |
| Fixed narration kept intact | ❌ | "Before doing the real editing, you first cut out the 'dead space' which is typically silence." It cuts parts of the recording. |
| Script / word alignment | ○ | Not mentioned. |
| Hard jump-cut adjacency rule | ○ | Not mentioned. |
| Loudness −14 LUFS | ○ | Loudness is used to decide cuts ("most notably audio loudness"), not to normalise the output. |
| Freeze / black QC | ○ | Not mentioned. |
| SRT captions | ○ | Not mentioned. |
| Pro-editor export | ✅ | "Exporting to Editors": Premiere, Resolve, Final Cut Pro, ShotCut, Kdenlive, CMX 3600 EDL. |
| Episode notes | ○ | Not mentioned. |
| Skills for 3 agents | ○ | It lists "Skills" installed with an `npx skills add` command. The README does not say which agents they are for. |
| Demo without media | ○ | Not mentioned. |

## Transcript editor

| Feature | Status | Evidence from its README |
| --- | --- | --- |
| Fixed narration kept intact | ○ | Not mentioned. It removes silence and repeated takes from the recording. |
| Script / word alignment | ➖ | "remove silence, edit by transcript"; it transcribes locally with whisper.cpp. No script-to-narration mapping is described. |
| Hard jump-cut adjacency rule | ○ | Not mentioned. |
| Loudness −14 LUFS | ✅ | "Even out the exported mp4's volume to a target (-14 LUFS for YouTube ...), measured in two passes." |
| Freeze / black QC | ○ | Not mentioned. It has a "cut check" that "flags any cut that may clip a word". |
| SRT captions | ✅ | "In the Premiere export, captions become `.srt` files." |
| Pro-editor export | ✅ | "export to Final Cut Pro, DaVinci Resolve or Premiere Pro"; FCPXML 1.10 and Final Cut Pro 7 XML. |
| Episode notes | ○ | Not mentioned. |
| Skills for 3 agents | ➖ | It is a Claude Code skill and an MCP server. Other agents are not mentioned. |
| Demo without media | ○ | Its example scripts "run each recipe, or cut a short, on your own recording." It does not describe a demo that works without media. |

## Agent toolkit

| Feature | Status | Evidence from its README |
| --- | --- | --- |
| Fixed narration kept intact | ○ | Not mentioned. |
| Script / word alignment | ○ | It has optional local transcription for captions. No alignment to a script is described. |
| Hard jump-cut adjacency rule | ○ | Not mentioned. |
| Loudness −14 LUFS | ✅ | "...then normalize to -14 LUFS." |
| Freeze / black QC | ➖ | "Quality gates catch black frames, silence and bad loudness before you see the cut." Black frames are covered; frozen frames are not mentioned. |
| SRT captions | ➖ | Its Python example writes `captions.srt`. and "subtitle sidecars". It shows an SRT as an option, and captions are mainly burned in. |
| Pro-editor export | ○ | Not mentioned. |
| Episode notes | ○ | Its "Video Receipt" records what was asked and what ran. That is a record of one job, not lessons carried to the next. |
| Skills for 3 agents | ➖ | It is an MCP server for agents such as Claude Code and Codex, not a set of skills. Grok Bot is not mentioned. |
| Demo without media | ○ | Not mentioned. |

## Editor skills

| Feature | Status | Evidence from its README |
| --- | --- | --- |
| Fixed narration kept intact | ○ | "Claude imports, cuts retakes and dead air ...". It does not describe a separate fixed narration track. |
| Script / word alignment | ➖ | Requires "a speech-to-text API with word timestamps". Aligning a script is not described. |
| Hard jump-cut adjacency rule | ○ | The `vlog-pacing` skill lists "jump-cut zoom", a style effect, not a check against jump cuts. |
| Loudness −14 LUFS | ➖ | The `voice-and-audio` skill covers "loudness normalize". No target value is given. |
| Freeze / black QC | ○ | Not mentioned. |
| SRT captions | ○ | The `captions` skill writes captions; the file format is not stated. |
| Pro-editor export | ➖ | It builds the edit inside DaVinci Resolve through its scripting API ("build in Resolve"), rather than exporting a file. |
| Episode notes | ✅ | "Claude adds every lesson to your `CLAUDE.md` so the next video starts smarter." |
| Skills for 3 agents | ➖ | It is a set of Claude Code skills. Other agents are not mentioned. |
| Demo without media | ○ | Not mentioned. |

## Screen recorder

| Feature | Status | Evidence from its README |
| --- | --- | --- |
| Fixed narration kept intact | ○ | Not mentioned. |
| Script / word alignment | ➖ | "Whisper transcription (`helpers/transcribe_whisper.py`)" with timestamps for subtitles. |
| Hard jump-cut adjacency rule | ○ | Not mentioned. |
| Loudness −14 LUFS | ○ | Not mentioned. |
| Freeze / black QC | ○ | Not mentioned. |
| SRT captions | ✅ | Its file tree lists `edit/final.srt`. |
| Pro-editor export | ○ | Not mentioned. |
| Episode notes | ➖ | Script drafts and finals are stored in `_scripts/feedback/`, "which the agent uses in later scripts to learn how you correct it". That covers script writing, not editing. |
| Skills for 3 agents | ○ | It hands work to "Claude Code or Codex". It does not describe skills for them. |
| Demo without media | ○ | Not mentioned. |

## AI video agent

| Feature | Status | Evidence from its README |
| --- | --- | --- |
| Fixed narration kept intact | ❌ | It "automatically construct[s] storylines and context-aware narration" and recommends voiceovers. It creates narration rather than keeping a supplied one intact. |
| Script / word alignment | ➖ | Its news lists an "ASR-based rough cut skill" with "timestamp-aligned segmentation". |
| Hard jump-cut adjacency rule | ○ | Not mentioned. |
| Loudness −14 LUFS | ○ | Not mentioned. |
| Freeze / black QC | ○ | Not mentioned. |
| SRT captions | ○ | Not mentioned. |
| Pro-editor export | ○ | Not mentioned. |
| Episode notes | ○ | Its file tree lists `storage/` as "Agent Memory". What it keeps is not described. |
| Skills for 3 agents | ➖ | It includes skills for Claude Code. Other agents are not mentioned. |
| Demo without media | ○ | It links to hosted demos (Hugging Face, ModelScope). It does not state that a demo runs locally without media. |
