# The timed script (alignment.json)

Captions need to know when each line of the script is spoken. cutmaster does not listen to the narration to work that out. You give it a file, `alignment.json`, with the script as timed lines. Any transcription or forced-alignment tool can produce one, or you can write it by hand, as the demo does ([`examples/make_demo.py`](../examples/make_demo.py) writes [`examples/demo/alignment.json`](../examples/demo/alignment.json)).

The narration itself is never cut or retimed. The file only says where each line sits in it.

## Format

```json
{
  "lines": [
    {"start": 0.3, "end": 2.7, "text": "Story comes first."},
    {"start": 3.3, "end": 5.7, "text": "Cut on the breath."}
  ],
  "words": [
    {"w": "Story", "s": 0.3, "e": 1.1}
  ]
}
```

| Field | Required | Meaning |
| --- | --- | --- |
| `lines` | yes | The script, one entry per caption line, in order. |
| `lines[].start`, `lines[].end` | yes | Seconds from the start of the narration. `0 <= start < end`. |
| `lines[].text` | yes | The caption text. Not empty. |
| `words` | no | Per-word times (`w`, `s`, `e`). Kept for your own tools. cutmaster does not read it yet. |

A bare list of lines, without the surrounding object, is accepted too.

## Where it goes

By default `all` and `captions` read `alignment.json` in the same folder as the config file. To keep it somewhere else, set the `alignment` key in the config, or pass `--alignment` to `captions`.

```json
{ "alignment": "timing/lines.json" }
```

The file is an input, so keep it outside `build/`, which is safe to delete.

## When it is missing

`python -m cutmaster all` stops before doing any work and prints this format, so you are not left with a half-made episode. You have two ways forward:

- **Add the file.** Then `all` writes an SRT with everything else.
- **Skip captions.** `python -m cutmaster all --config <config> --no-captions` runs every other step. The run report records that captions were skipped.

`python -m cutmaster captions` on its own gives the same message when the file is missing, and tells you what is wrong if the file is not valid.

## How the lines become captions

Each line becomes a caption. A long line is split at sentence breaks, preferably on a pause in the narration, and wrapped to two lines of about 42 characters. A caption lasts at least 0.6 seconds, and ends 0.05 seconds before the next line starts.
