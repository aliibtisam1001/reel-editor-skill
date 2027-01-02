# Removing long silences

Optional. Without `--cuts`, `prep` keeps the whole video. Cutting is a separate,
reviewable step because a pause can be deliberate: a beat before a punchline, or
a moment where the speaker shows something.

```text
python "<skill_dir>/scripts/reel.py" cuts plan "<input_video>" "<cuts.json>"
python "<skill_dir>/scripts/reel.py" cuts retime "<cuts.json>" "<transcript>" "<new_transcript>"
python "<skill_dir>/scripts/reel.py" prep "<input_video>" "<work_dir>" --cuts "<cuts.json>" --compact
```

Skip `cuts retime` if there is no transcript yet; transcribe the prepared audio
instead. After `prep --cuts`, use only the retimed transcript with `plan init`
and `audit`. The original times no longer match the footage.

## Plan

`cuts plan` only reads the video. It finds silences after the same loudness
normalization as `prep`, so quiet recordings are not mistaken for silence.

| Option | Default | Meaning |
| --- | --- | --- |
| `--min-silence` | `0.6` | Shortest silence to cut, in seconds |
| `--padding` | `0.12` | Silence kept next to speech, in seconds |
| `--noise-db` | `-30` | Level below which audio counts as silence |

Raise `--padding` if word endings sound clipped. With a noisy background, raise
`--noise-db` (for example `-25`) if pauses are missed. Detection measures level,
not speech: music or loud noise is kept, and very soft words can be cut.

## Review

```json
{
  "version": 1,
  "source_duration": 12.0,
  "settings": {"min_silence": 0.6, "padding": 0.12, "noise_db": -30.0},
  "keep": [{"start": 0.0, "end": 4.1}, {"start": 5.9, "end": 12.0}]
}
```

`keep` lists the parts of the original video that remain, in seconds. Edit it to
restore a pause or remove a bad take. Segments must be in order, must not
overlap, and must fit in the video. At most 500 are allowed. `settings` is
informational. A video without audio needs a handwritten file.

`prep` rejects an invalid file, or one planned for a video of a different
length, before creating the project. Segment edges round to the nearest 1/30
second so that picture and sound stay aligned across cuts. `prep.json` records
the applied segments under `cuts`.

## Retime

`cuts retime` accepts the [supported transcript formats](timed-transcript.md)
and writes the same format. Entries that fall entirely inside a removed range
are left out and listed under `dropped`. Check that list: dropped words mean
speech was cut. Extra fields in word-level JSON are not copied.

Supply `prep --cuts --framing auto --face-boxes` with face boxes timed against
the original video. `prep` retimes them before choosing the crop and writing
`faces.json`. The latest sample in a removed gap carries forward to the cut until
the next sample takes effect. Samples at or after the end of the final kept range
are dropped. If no face boxes remain, auto framing falls back to a center crop.
The geometry checks in `audit` and `verify` use the prepared video's timeline,
as do boxes given to the separate `faces` command.

`cuts plan` and `cuts retime` refuse to replace an existing file without
`--force`, and never replace their own inputs.

## After cutting

Each cut is a visible jump. Look at frames around the cuts, and consider starting
a punch-in zoom at a cut so the jump reads as intentional. Cuts have no audio
crossfade, so ask the user to listen if the host cannot.
