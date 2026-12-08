# Use cutmaster with an AI agent

cutmaster is a normal command-line tool, so any agent that can run shell commands can drive it. This repository also ships the instructions that turn an agent into an editor: an `AGENTS.md` and two skills. They work in Claude Code, Codex, Antigravity and Grok Bot.

## What is in the repository

```
AGENTS.md                         Persona, editing rules and pipeline commands (all tools)
CLAUDE.md                         One line, "@AGENTS.md", for Claude Code
.agents/skills/                   The skills. The only copy to edit.
├── getting-started/SKILL.md      First chat with a new channel owner
└── youtube-longform-edit/SKILL.md  The full edit workflow
.claude/skills/                   Symlinks to the folders above, for Claude Code
grok-bot/profile.json             Persona text for a Grok Bot
scripts/install_skills.py         Copies the skills into your home folder or another project
```

The skills use the open [Agent Skills](https://agentskills.io) format: a folder with a `SKILL.md` that starts with YAML `name` and `description`. The three coding agents read that format, so the content is written once. They differ in where they look for it:

| Tool | Project instructions | Project skills | Personal skills |
| --- | --- | --- | --- |
| Claude Code | `CLAUDE.md` (imports `AGENTS.md`) | `.claude/skills/<name>/` | `~/.claude/skills/` |
| Codex | `AGENTS.md` | `.agents/skills/<name>/` | `~/.agents/skills/` |
| Antigravity | `AGENTS.md` or `GEMINI.md` | `.agents/skills/<name>/` | `~/.gemini/config/skills/` |
| Grok Bot | the persona in `grok-bot/profile.json` | add each `SKILL.md` to the bot | n/a |

Codex and Antigravity share `.agents/skills/`, so that folder is the single source. Claude Code reads only `.claude/skills/`, so that folder holds symlinks to the shared one. Claude Code and Codex both follow symlinked skill folders.

Sources: [Claude Code skills](https://code.claude.com/docs/en/skills), [Claude Code memory and AGENTS.md](https://code.claude.com/docs/en/memory), [Codex skills](https://developers.openai.com/codex/skills), [Antigravity skills](https://antigravity.google/docs/skills), [Antigravity rules](https://antigravity.google/docs/rules). Checked on 8 December 2026. Tool locations change, so check the tool's own docs if a skill does not appear.

## Set up

Install cutmaster first, on the machine where the agent works:

```
git clone https://github.com/shiva-prakash-vm/cutmaster.git
cd cutmaster
python3 -m venv .venv            # Windows: py -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\activate
pip install -e ".[align]"
```

Keep the environment active when you start the agent from that terminal, so the agent's `python -m cutmaster` finds the package. `[align]` adds Whisper for captions and can be left out; without it the agent runs `all --skip-align`.

You also need FFmpeg on the `PATH`.

### Claude Code

Open Claude Code in the cloned repository. It reads `CLAUDE.md`, which imports `AGENTS.md`, and finds both skills in `.claude/skills/`. Run `/youtube-longform-edit`, or say "cut this episode". For a first channel, run `/getting-started`.

To use the skills from an episode folder elsewhere: `python scripts/install_skills.py --tool claude` (copies into `~/.claude/skills`).

### Codex

Start `codex` in the cloned repository. It reads `AGENTS.md` and finds the skills in `.agents/skills/`. Type `$youtube-longform-edit`, or run `/skills` to see them.

For an episode folder elsewhere: `python scripts/install_skills.py --tool codex` (copies into `~/.agents/skills`).

### Antigravity

Open the cloned repository in Antigravity (App, IDE or `agy`). It reads `AGENTS.md` and finds the skills in `.agents/skills/`. Type `/youtube-longform-edit`, or just describe the task.

For an episode folder elsewhere: `python scripts/install_skills.py --tool antigravity` (copies into `~/.gemini/config/skills`).

### Grok Bot

See [grok-bot.md](grok-bot.md): paste the persona from `grok-bot/profile.json` and add the two skills from `.agents/skills/`.

### Another project or machine

`python scripts/install_skills.py --tool all --project path/to/episodes` writes `.claude/skills/` and `.agents/skills/` inside that project. Add `--link` to make symlinks to this checkout instead of copies. Without `--project`, the skills go into your home folder.

## What the agent does

It follows the skill: read the episode notes, intake, build the edit list around the narration, apply the adjacency rule, render, run QC, export, deliver, and record lessons as notes. [How it works](how-it-works.md) describes the pipeline; the rules are in [AGENTS.md](../AGENTS.md).

## Keep it in step

Edit only `.agents/skills/`. `python -m unittest discover -s tests` fails if a `SKILL.md` breaks the format (name equals the folder, description at most 1,024 characters, body under 500 lines), if `.claude/skills/` stops pointing at the shared folder, or if `grok-bot/` grows a second copy.

On Windows, Git only creates the symlinks in `.claude/skills/` when symlinks are enabled (`git config core.symlinks true` and Developer Mode). If they come out as plain files, run `python scripts/install_skills.py --tool claude --project .` instead.

## Not covered

The skills are Markdown, not plugins. Claude Code, Codex and Antigravity can each package skills as a plugin for a marketplace, but this repository does not ship one.
