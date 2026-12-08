# Contributing

Thanks for helping. The project is small on purpose, so the process is too.

## Set up

```
git clone https://github.com/shiva-prakash-vm/cutmaster.git
cd cutmaster
python3 -m venv .venv            # Windows: py -m venv .venv
source .venv/bin/activate        # Windows: .\.venv\Scripts\activate
pip install -e .
```

You need Python 3.10+ and FFmpeg. Add `pip install -e ".[align]"` only if you work on the `align` command.

## Check your change

Run the synthetic demo. It exercises every command except `align` and takes about ten seconds:

```
python examples/make_demo.py
python -m cutmaster all --config examples/demo/config.json
```

Then run the unit tests with `python -m unittest discover -s tests`. They also check that the agent skills in `.agents/skills/` stay valid for every tool. A good change leaves the demo ending in `QC passed` and the tests green. If you touch a command's options, run `python -m cutmaster <command> --help` and keep the docs in `docs/` in step.

## Pull requests

- Keep each pull request to one idea, and say what you ran to check it.
- Match the existing style: standard library only, type hints, short functions.
- Never commit real footage, audio, or personal content. Test media must be generated with FFmpeg, as `examples/make_demo.py` does.

## Agent skills

The skills in `.agents/skills/` are the only copy. `.claude/skills/` holds symlinks to them, and `grok-bot/` holds only the persona. Edit the skills in `.agents/skills/`, and see [docs/agents.md](docs/agents.md) for how each tool finds them.

## README images

The images in `.github/assets/` are rendered from the HTML in `.github/assets/src/`. Edit the HTML, then rebuild:

```
pip install playwright
python .github/assets/src/build.py
```

This needs Chrome or Chromium, FFmpeg, and the [Inter](https://rsms.me/inter/) font installed.
