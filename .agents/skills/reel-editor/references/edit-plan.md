# Declarative edit plans

An edit plan is an optional, portable alternative to hand-authoring HyperFrames
HTML. It describes chapters, caption beats, and zooms in `edit-plan.json`; the
compiler renders deterministic HTML/GSAP into `hf_app/`. Hand-authored projects
remain fully supported, and `audit` also checks them.

## Workflow

1. `python <skill>/scripts/reel.py prep <video> <work_dir>` creates `prep.json`
   and the footage starter.
2. Optional: `python <skill>/scripts/reel.py plan init <work_dir> --transcript <file>`
   writes a skeleton `edit-plan.json` (`--force` overwrites an existing plan).
   A transcript may be a phrase file (`start - end  text` per line),
   [plain-text SRT](timed-transcript.md#plain-text-srt) or
   word-level JSON (`{"version":1,"words":[{"text","start","end"}]}`). Phrase
   and SRT transcripts use estimated inner caption timings. Word JSON uses exact
   word times. `plan init` never invents accents.
3. Edit `edit-plan.json` using `resources/edit-plan.schema.json` and the rules
   below.
4. `python <skill>/scripts/reel.py compile <work_dir>` validates the plan,
   checks local assets under `hf_app/assets/`, and writes `index.html` plus
   `compositions/*.html`. It records SHA-256 hashes in
   `<work_dir>/.reel-generated.json` and `compile-report.json`.
5. `python <skill>/scripts/reel.py audit <work_dir> [--transcript <file>]`
   performs semantic and static checks and writes `audit-report.json`.
6. Run `verify` and `render` as usual. `verify` includes an additive `geometry`
   section when `faces.json` exists.

`--compact` prints concise JSON while keeping complete reports on disk.

## Export a subtitle sidecar

Export the caption beats in an existing `edit-plan.json` without preparing or
rendering media. The portable Python command needs no Node, FFmpeg, browser,
network access, or additional packages.

```text
python "<skill>/scripts/reel.py" plan export-srt work captions.srt --compact
```

The UTF-8 SRT has one numbered cue per caption beat, using its global start,
end, and text exactly as authored (no generated accent or HTML styling). Times
round to the nearest millisecond, with half milliseconds rounding up (at most
0.5 ms of difference). The command refuses malformed or empty captions,
overlaps, times outside the plan duration, collapsed intervals after rounding,
and times that cannot fit the SRT reader's two-digit hour field. It prints JSON
with `output_path` and `cue_count`, never changes the input plan, and requires
an explicit `.srt` file in an existing directory. Existing output is protected
unless you pass `--force`; staged writes keep the previous file intact if
validation or writing fails. No-force publication uses a same-directory hard
link to prevent overwriting a file that appears during staging; if the file
system does not support hard links it fails without writing the destination.

## Try a 12-second edit

The [example plan](../resources/examples/minimal-edit-plan.json) zooms in on
a square at 4.5s and pulls back at 7s. The clip is silent. All captions and
speech cues are fictional.

After [setup](../SKILL.md#portable-setup), start in an empty workspace and
replace `<skill>` with the folder containing `SKILL.md`. Use `prep` to create
the `prep.json` that the compiler needs. The separate `sample` demo skips this step.

```text
ffmpeg -f lavfi -i "color=c=0x102038:s=540x960:r=30:d=12,drawbox=x=180:y=350:w=180:h=180:c=0x45D5BD:t=8" -c:v libx264 -pix_fmt yuv420p input.mp4
python "<skill>/scripts/reel.py" prep input.mp4 work --compact
```

Copy `<skill>/resources/examples/minimal-edit-plan.json` to `work/edit-plan.json`.
Compile the plan, audit it and check the result in a browser.

```text
python "<skill>/scripts/reel.py" compile work --compact
python "<skill>/scripts/reel.py" audit work --compact
python "<skill>/scripts/reel.py" verify work "0.5,4.4,4.6,5,7.3,9.5,11.9" --compact
```

Inspect `work/hf_app/snapshots/contact-sheet*.jpg` for the zoom and the closing
hold before rendering.

```text
python "<skill>/scripts/reel.py" render work output.mp4 --compact
```

For real footage, match the chapters and plan duration to the new `prep.json`.
Replace the fictional captions and cues with words and timings from the audio
or a [timed transcript](timed-transcript.md).

## Plan v1 rules

Top-level keys are exactly `version` (`1`), `duration`, `chapters`, `captions`,
and `zooms`.

- **Chapters** cover the whole video without gaps or overlap, beginning at 0,
  ending at `duration`, with unique safe slug `id` values (`ch1`, `how-to`).
  The player ids `captions`, `main`, `root`, `video-stage`, and `main-video`
  are reserved and cannot be used as chapter ids.
  Kinds: `hook` (`title`, optional `accent`, `stickers`), `section` (`heading`,
  optional `accent`, `heading_at`, `stickers`, `callout`), `list` (`heading`,
  required `items[{text, at, highlight?}]`, optional `callout`), and `card`
  (`heading`, required `card{src, left, top, width, height, at?, alt?}`).
- **Cue timing**: local `at` / `heading_at` delays must leave room for the
  0.18s pop inside the chapter. The final chapter must hold its last reveal for
  at least 2.0s whenever the video itself is at least 2s long.
- **Captions** are 1-4 words per beat, sentence case, ordered, non-overlapping,
  within `duration`. `accent` is an optional substring of the beat text.
- **Zooms** have `1.0 < scale <= 1.08`; `end` is optional (omitted holds to the
  video end). Zooms cannot touch/overlap including a 0.22s return transition,
  and need 0.22s after an explicit `end` (or after the zoomed interval when no
  `end` is given) to animate back before the video ends.
- **Assets** are local clean relative paths under `hf_app/assets/`; URLs,
  absolute paths, `.`/`..` segments, and missing files are rejected.

## Compiler safety

The compiler refuses to overwrite files that a user edited after the previous
compile (`--force` replaces the generated set intentionally). On a first
compile it may replace the prep starter `index.html` only when its hash matches
`starter_index_sha256` in `prep.json`; other existing composition files are
left alone unless `--force`. Writes are staged and applied with rollback, and
obsolete generated files that were not modified are removed.
Manifest entries are limited to `index.html` and `compositions/<slug>.html`
inside `hf_app`. Absolute paths, traversal, non-generated assets, and linked
files/directories (including Windows junctions) are rejected before any
generated files change, even with `--force`.

Generated HTML uses the bundled template CSS, fonts, and GSAP timeline markers
(`window.__timelines`) so browser verify/render still applies. Timeline scripts
must stay deterministic and seekable: no `Math.random`, current-time APIs,
runtime timers, or network requests.

## Audit findings

`audit-report.json` contains `ok`, `mode` (`plan` or `html`), `counts`,
`captions`, `findings`, and `geometry`. Findings carry stable `code`,
`severity`, `message`, and optional `file`/`line`/`time`/`chapter`/`source`.
Plan audit covers schema, timeline coverage, closing hold, caption semantics
and timing against a transcript, zoom limits/overlaps, and face-safe zooms
when `faces.json` is present. Static HTML audit checks local references,
external URLs, unsafe paths, nondeterministic/timer/network JS, timeline target
IDs, cue bounds, host tracks, caption semantics, and approximate CSS geometry
for hand-authored projects. Warnings never fail `audit`; errors exit nonzero.

### Cards and callouts over captions

`graphic_overlaps_caption` warns when a planned card or callout and a caption
are visible at the same time and their estimated boxes intersect. Touching time
boundaries or edges do not count. The check needs no `faces.json` and runs once
the plan has no validation errors.

`details` gives `graphic_id` and `caption_id` (as in the compiled HTML, such as
`ch2-callout` and `cap-01`), `graphic_kind`, `caption_text`, `overlap_start`/`overlap_end` in global seconds, and both boxes
as `x`, `y`, `w`, `h` in 1080x1920 pixels. Move, resize, or retime the graphic,
then compile and audit again.

The finding appears in top-level `findings` and `counts`, not in the
face-only `geometry` section. With `--compact`, read the details in
`audit-report.json`.

Text bounds are estimates. A caption's box spans the full caption column, so a
graphic beside a short caption can also be reported. Stickers, headings, list
items, pop animations, and hand-authored HTML are not checked. No warning does
not prove that every rendered frame is clear: still inspect the snapshots.
