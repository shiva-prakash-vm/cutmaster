# Configuration

An episode is described by one JSON file. Start from [`examples/config.example.json`](../examples/config.example.json) or the working [`examples/demo/config.json`](../examples/demo/config.json).

**Paths.** A relative path resolves from the folder that holds the config file, so a config works from any working directory.

## Top-level keys

| Key | Default | Description |
| --- | --- | --- |
| `narration` | required | Path to the master audio track (WAV or any format FFmpeg reads). It is never cut or retimed. |
| `script` | none | Plain text file, one beat per line. Used by `align` and `captions`. |
| `clips` | required | Map of clip name to clip settings. See below. |
| `cuts` | required | Ordered list of cuts. See below. |
| `end` | last cut's `t` | Time in seconds where the episode ends. |
| `output_name` | `episode` | Prefix for the files in `out/`. |
| `work_dir` | `build` | Folder for intermediate files. |
| `out_dir` | `out` | Folder for the deliverables. |
| `width`, `height` | 1920, 1080 | Output frame size. |
| `fps` | 24 | Output frame rate. |
| `crf` | 18 | x264 quality for the master (lower is better). |
| `loudness_i` | −14 | Target integrated loudness in LUFS. |
| `loudness_tp` | −1.0 | True-peak ceiling in dBTP. |
| `loudness_lra` | 11 | Target loudness range. |
| `fade_out` | 1.0 | Seconds of fade at the end of the last segment. `0` turns it off. |
| `hold_max` | 1.6 | Longest allowed hold of a graphic's last frame, in seconds. |
| `unique_animations` | `true` | Reject an edit list that uses the same graphic twice. |
| `notes` | none | Markdown file of episode notes. `all` prints it first. See [notes.md](notes.md). |
| `whisper_model` | `medium` | Whisper model for `align`. |
| `language` | none | Language code passed to Whisper, for example `en`. |
| `whisper_prompt` | empty | Optional prompt that biases Whisper toward names and terms. |

## Clips

Each entry in `clips` has a `path` and a `kind`.

| Key | Applies to | Description |
| --- | --- | --- |
| `path` | all | Media file. |
| `kind` | all | `presenter` (default) or `animation`. |
| `family` | presenter | `front` (default) or `side`. |
| `framing` | presenter | `wide` (default) or `tight`. |
| `angle` | presenter | Optional label. Two equal labels back to back are rejected. |
| `joins` | presenter | Times in the source where two takes were joined. No cut may straddle one. |
| `last_good` | animation | Last usable time in the file. The picture holds on this frame if the slot is longer. |
| `filters` | all | Extra FFmpeg video filters appended to this clip's chain. |

## Cuts

Each entry in `cuts` starts a new shot at time `t`. The shot lasts until the next cut, or until `end`.

| Key | Description |
| --- | --- |
| `t` | Start time in the episode, in seconds. Required. |
| `clip` | Name of an entry in `clips`. Required. |
| `src_in` | Where to start in the source clip, in seconds. Default `0`. |
| `framing` | Override the clip's framing for this cut only. |
| `last` | Override the clip's `last_good` for this cut only. |
| `filters` | Override the clip's `filters` for this cut only. |
| `note` | Free text shown in the edit list. |

## Command options

Every command takes `--config`. Other options are listed by `python -m cutmaster <command> --help`. The ones you are most likely to want:

| Command | Option | Description |
| --- | --- | --- |
| `all` | `--skip-align`, `--realign` | Never run Whisper, or run it even if `alignment.json` exists. |
| `all`, `render` | `--skip-proxy`, `--skip-upload` | Skip the proxy or the upload encode. |
| `render` | `--only 2,3` | Re-render only these segments. |
| `edl` | `--skip-probe` | Check the rules without reading media files. |
| `qc` | `--json report.json` | Also write the QC report to a file. |
| `all` | `--skip-export` | Do not write the FCPXML and Premiere XML. |
| `export` | `--format`, `--output-dir` | `fcpxml`, `premiere` or `all`, and where to write. |
| `notes` | `add TEXT --tag T`, `list --tag T --last N` | Add or list notes. `--file` picks the file. |
