# Export to Final Cut Pro, DaVinci Resolve and Premiere Pro

`export` turns the edit list into a timeline a person can open and finish by hand.

```
python -m cutmaster export --config episode/config.json                  # both formats
python -m cutmaster export --config episode/config.json --format fcpxml
python -m cutmaster export --config episode/config.json --format premiere --output-dir deliver/
```

`all` runs it after `captions` and before `qc`. Skip it there with `--skip-export`.

## What you get

| Format | File | Opens in |
| --- | --- | --- |
| `fcpxml` | `out/<name>.fcpxml` | Final Cut Pro, DaVinci Resolve |
| `premiere` | `out/<name>_premiere.xml` | Premiere Pro (Final Cut Pro 7 style XML, "xmeml" version 4) |

The FCPXML is version 1.9. In Final Cut use File, Import, XML. In Resolve use File, Import, Timeline. In Premiere use File, Import.

## What is in the timeline

- **Picture.** One video track. Each cut in the edit list is a clip with the same start, length and in-point as the render, counted in whole frames of your `fps`. FCPXML writes them as rational times such as `72/24s`.
- **Narration.** The narration sits on its own audio track as the master, from the first frame to the last, and is not trimmed. In FCPXML it is a connected clip on lane -1 with the dialogue role. In Premiere XML it has one audio track per channel (two for a stereo file).
- **Source media.** Files are referenced by absolute path and are not copied. Move the episode folder and the editor will ask you to relink.
- **Tight shots.** A presenter shot with `framing: tight` carries a 130% scale, the same crop the render applies.
- **Cut notes.** The `note` on each cut is kept as a clip note (FCPXML) or comment (Premiere).
- **Presenter audio.** Presenter and graphic audio is ignored by the render, so in FCPXML any source audio is muted. The narration is the only sound.

## Checks

Right after writing, each file is parsed again and compared with the edit list. The command fails, and says what differs, if:

- a clip's offset, duration or source start does not match its cut
- the clips are not back to back, or do not end where the episode ends
- a clip runs past the end of its source file
- a source file is missing
- the narration is not a single clip spanning the whole episode on its own track

## Sample

`examples/sample-output/` holds the export of the synthetic demo. Its file paths read `/path/to/cutmaster/...` because the real ones depend on where you cloned the repo, so use it to see the structure, not to import. Run the demo to get files you can open:

```
python examples/make_demo.py
python -m cutmaster all --config examples/demo/config.json
```

## Limits

- **Held frames.** If a graphic is shorter than its slot, the render holds its last frame. The export cannot express that, so it leaves a gap for the held part and prints a note. Extend the clip in your editor.
- **Mixed frame rates.** The files are exact, but sources at a different frame rate from `fps` are untested in the editors. Conform your sources to one rate where you can.
- **Not opened in the editors here.** The files were parsed and checked against the edit list, and read back with the independent OpenTimelineIO importers. They have not been opened in Final Cut, Resolve or Premiere on this project, so treat the first import as a check.
- **Cuts only.** There are no transitions, colour or effects beyond the tight-shot scale.
