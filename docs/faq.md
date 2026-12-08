# FAQ

**Does cutmaster transcribe or align my narration?**
No. Captions come from a file you supply, `alignment.json`: your script as timed lines. Any transcription tool can make one, or you can write it by hand. See [alignment.md](alignment.md) for the format.

**What if I have no `alignment.json`?**
`all` stops before doing any work and shows the format. Add the file, or run `python -m cutmaster all --config <config> --no-captions` to run every other step and leave out the SRT.

**How does the demo get its timings?**
The demo narration is made of synthetic tones, so `examples/make_demo.py` writes `examples/demo/alignment.json` by hand.

**Does cutmaster ever change my narration?**
No. It adjusts loudness on the final mix, and lays everything else around it. Timing and content are untouched.

**What is a jump cut, and how does cutmaster stop one?**
Two nearly identical shots of the same person in a row make the picture skip. cutmaster rejects any edit list where two presenter shots share both camera family and framing. See [How it works](how-it-works.md#invisible-cuts).

**`edl` fails with "adjacent presenter shots share camera family and framing".**
Change one of the two cuts to a clip with a different `family` or `framing`, or put a graphic between them.

**`edl` fails with "overlap" or "overruns".**
Two cuts use the same stretch of a source clip, or a cut runs past the end of its file. Move `src_in` or use another take.

**`qc` reports a freeze.**
A stretch of the master has no motion for half a second or more. Often it is a graphic that ends before its slot does. Set `last_good` on the clip, shorten the slot, or pick a longer graphic.

**Where do relative paths come from?**
The folder that holds the config file, not your current directory.

**Can I finish the edit in Final Cut, Resolve or Premiere?**
Yes. `python -m cutmaster export` writes FCPXML and Premiere XML with the narration on its own track. See [export.md](export.md).

**How do I make the next episode better?**
Add a note after each review with `python -m cutmaster notes add`, and set `notes` in the config. `all` prints the notes first. See [notes.md](notes.md).

**Can I add music?**
Not in this version. The master contains the narration only. Add music in your editor afterwards, or mix it into the narration file first.

**Which platforms does it run on?**
It is developed and tested on Linux. It only needs Python and FFmpeg, so macOS should work. Windows is untested.

**Can I use it without an AI agent?**
Yes. The skills and `AGENTS.md` are optional. The `cutmaster` package is a normal command-line tool.

**Which agents does it support?**
Claude Code, Codex and Grok Bot, from the same skills. See [agents.md](agents.md).

**Is the code safe to share?**
The repository contains no real footage or audio. The demo media is generated on your machine and ignored by git.
