---
name: reel-editor
description: Edit supplied talking-head footage into vertical reels with automatic speech-timed punch-in zooms, animated hooks, short captions, progressive lists, and cards using a local Hyperframes workflow. Use when asked to edit or render a reel from a video file.
---

# Reel Editor

Target: 1080x1920, 30 fps, speech near -14 LUFS. Read the
[style sheet](references/reel-style-sheet.md) and
[composition patterns](references/hyperframes-patterns.md) before authoring.
For opt-in plan/compiler work read [declarative edit plans](references/edit-plan.md);
for optional face framing and geometry read
[face-aware framing](references/face-framing.md). To shorten long pauses read
[silence cuts](references/silence-cuts.md).

## Default: add motion based on the speech

A normal request to edit a reel includes speech-timed zooms and animations.
Add them as part of the edit without waiting for the user to ask separately.
Respect an explicit request for a static or more restrained style.

- Identify emphasis, important names/numbers, contrasts, list items, topic
  changes, and the closing call to action from actual audio or a timed
  transcript. Use those moments to choose motion cues. A transcript supports
  word/phrase timing; do not claim to hear vocal emphasis from text alone.
- Add subtle 1.06-1.08x punch-in zooms on important phrases, returning toward 1x
  at a phrase boundary, pause, or section change. Use approximately 0.22s easing.
  Aim for a meaningful visual change around every four seconds when appropriate;
  vary the timing with the speech instead of applying a fixed zoom loop.
- Pop the hook in at the opening, animate short captions as their words begin,
  reveal each list point when it is mentioned, and introduce relevant cards or
  stickers alongside the corresponding claim. Use the 0.18s pop style rather
  than constant movement. Let a strong emphasis cue breathe instead of stacking
  several effects on the same word.
- Keep the speaker's face, head, and microphone clear throughout the zoom.
  Reduce the zoom or adjust framing if the crop is too tight. Keep the closing
  message readable for at least two seconds when the source duration permits.
- Implement these decisions in the authored GSAP timelines, then inspect frames
  before, during, and after representative cues. Preparation still produces a
  footage-only starter; the agent adds speech-driven motion during authoring.

## Portable setup

This entire directory is the installable skill. Keep `scripts/`, `references/`,
`resources/`, `LICENSE`, and `package.json` together. No sibling project, other skill,
API key, or paid service is required for this local workflow.

Resolve `<skill_dir>` to the absolute directory containing this SKILL.md.
Commands work from any working directory. Use `python3` if that is the local
Python 3 command. The host needs Python 3.10+, Node.js 22.19+, FFmpeg, and FFprobe.
The helper scripts use Python's standard library only. Optional
`opencv-python-headless` enables automatic face-box detection; it is lazy-loaded
and never required for `doctor` to report `ok: true`, packaging, or default
tests.

```text
python "<skill_dir>/scripts/reel.py" --version
python "<skill_dir>/scripts/reel.py" doctor
python "<skill_dir>/scripts/reel.py" setup
```
Use `--version` to print the installed skill version and exit. It reads the
version from this skill directory's `package.json` and does not run setup or
check external tools.

`doctor` includes a `next_steps` list with setup hints for missing or
unsupported prerequisites; it is empty when `ok` is true. Its additive
`optional.opencv` boolean reports whether automatic face detection is available.

Run setup only if the pinned Hyperframes CLI is missing. It installs npm
dependencies locally inside this skill, without changing global agent settings.
First browser use and optional speech models may require downloads. Use the
host's normal permission flow for processes, downloads, and media access.

## Editing workflow

1. Prepare the local input into a NEW work directory in the user's workspace:

   ```text
   python "<skill_dir>/scripts/reel.py" prep "<input_video>" "<work_dir>" --compact
   ```

   Read the JSON response and `prep.json`. Preparation normalizes media, copies
   all required assets into `hf_app`, and creates a footage-only `index.html`.
   It also creates `frames/grid.png`, `frames/measure_grid.png`, and, for sources
   with audio, `audio.mp3` and `speech_timeline.txt`. Existing projects are
   preserved; use a new work directory when preparing again. The report also
   records `framing`, `faces_json`, and the starter `starter_index_sha256`.
   For a remote link, obtain a local file through an available authorized
   connector first; there is no requirement for a particular downloader.

   The default 9:16 crop is unchanged center framing. For optional face-aware
   cropping and geometry, add `--framing auto` and optionally
   `--face-boxes <boxes.json>` (raw input coordinates), or run
   `reel.py faces <work_dir> --face-boxes <boxes.json>` after `prep`. When faces
   are detected or supplied, `faces.json` records protected heuristic boxes,
   `safe_zoom_max`, and warnings. Without OpenCV or boxes, `--framing auto`
   falls back to the center crop with an explicit warning. Follow the
   [face-aware framing guide](references/face-framing.md) for the JSON formats.

   If the user wants pauses or dead air removed, run `reel.py cuts plan` BEFORE
   `prep`, review the proposed `keep` segments, and pass the file with `--cuts`.
   Retime any supplied transcript with `reel.py cuts retime`. Follow the
   [silence-cuts guide](references/silence-cuts.md). Do not cut without being asked.

2. Inspect the full frame grid and listen to the speech with the host's media
   tools. Measure the head/mic bounds including punch-ins. The silence/energy
   file is NOT a transcript. If audio input is unsupported, use a supplied timed
   transcript or local ASR. For a supplied transcript, follow the
   [timed transcript guide](references/timed-transcript.md). For local ASR, the
   CLI path comes from doctor:

   ```text
   node "<hyperframes_cli_path>" transcribe "<work_dir>/audio.mp3" --dir "<work_dir>/hf_app" --engine whisper --language en --model small.en --json
   ```

   Select the actual language/model. First ASR use may download its runtime and
   model. Do not infer words from energy bars. If neither speech inspection nor
   transcription is available, explain the missing capability and request a
   timed transcript or the relevant access.

3. Author the edit in one of two supported ways:

   - **Hand-authored HTML (default):** Study the working HTML in
     `resources/template/`. The example text is fictional and must not become
     the user's captions. Match the root duration to `prep.json`. Keep graphics
     above the head, captions clear of the face/mic, and review platform
     safe-zone findings. Place cues at observed speech times, not at the
     demonstration template's arbitrary timestamps.
   - **Declarative edit plan (optional):** Run
     `reel.py plan init <work_dir> --transcript <file>` to seed `edit-plan.json`,
     refine chapters, caption beats, and zooms using
     `resources/edit-plan.schema.json`, then run `reel.py compile <work_dir>`.
     The compiler writes deterministic `index.html` and `compositions/*.html`
     plus `.reel-generated.json` and `compile-report.json`; it reuses the same
     template CSS/GSAP markers and refuses to overwrite user-edited files unless
     `--force`. Never invent spoken cues from energy bars; use audio or a timed
     transcript. See the [edit-plan guide](references/edit-plan.md).

   `reel.py` prepares, compiles/checks, and renders; the agent chooses the edit.
   Include the default speech-timed zooms and animations above. At most one
   accent span per caption, 1-4 caption words per beat, sentence case, and keep
   the closing hold readable for at least 2s when the duration allows.

4. Audit the edit, then verify and inspect the actual snapshots:

   ```text
   python "<skill_dir>/scripts/reel.py" audit "<work_dir>" --compact
   python "<skill_dir>/scripts/reel.py" verify "<work_dir>" "0.2,2.5,6.5" --compact
   ```

   `audit` runs semantic/static checks over either a compiled plan or
   hand-authored HTML and writes `audit-report.json`; pass
   `--transcript <file>` to check caption wording and timing against timed
   speech. It also checks geometry when `faces.json` is present. `verify` runs
   the full Hyperframes checks and includes the additive `geometry` section;
   geometry errors gate `verify` only when geometry was actually checked.

   Choose times covering every scene and transition, all below the duration.
   Omit times for start/middle/end snapshots. Read `check-report.json` and open
   `hf_app/snapshots/contact-sheet*.jpg`. Fix errors and review warnings,
   particularly face overlap, safe zones, contrast, and closing holds.
   Confirm that zooms and reveals match the actual spoken phrases and that
   animated captions remain readable at their peak scale.
   Check that icons, stickers, and cards do not cover captions throughout their
   entrances, holds, and exits; a passing `verify` report does not rule out
   these overlaps. Move, shrink, or remove graphics that obscure the words.
   For edit plans, `audit` also reports estimated card/callout collisions as
   `graphic_overlaps_caption` warnings; visual review is still required.
   Recheck after HTML/CSS/timing changes; lint alone does not establish quality.
   Geometry findings are conservative: caption overlap with protected face
   boxes is an error for compiled plans and a warning estimate for hand CSS;
   top graphics are warnings because headroom and layout estimates are
   approximate.

5. Render to a NEW output filename:

   ```text
   python "<skill_dir>/scripts/reel.py" render "<work_dir>" "<output.mp4>" --compact
   ```

   Wait for completion. Confirm reported dimensions, fps, duration, and measured
   speech loudness near -14 LUFS. Report deviations honestly. Loudness measured
   is different from audio listened to. Return the output path.

## Token-efficient context and targeted edits

- Read this skill and the two core references once per task; reread changed or
  missing context as needed. Load the timed transcript, edit-plan, or face
  framing guide only when using that workflow. Avoid dumping installed CLI
  docs or entire asset files.
- Prefer `--compact` for `prep`, `plan init`, `faces`, `compile`, `audit`,
  `verify`, and `render`. It changes printed JSON, not processing, checks,
  snapshots, or failure status. Read `report_path` when details are needed.
  Full reports remain in `prep.json`, `compile-report.json`, `audit-report.json`,
  `verify-report.json`, and `render-report.json`; raw browser checks remain in
  `check-report.json`. Nonzero finding counts need review, and passing checks
  still require looking at the contact sheets. Process failures can still
  include detailed errors.
- Preparation and rendering print stage/elapsed updates to stderr while tools
  run; stdout remains JSON. Add `--quiet` to `prep` or `render` when progress
  would add unnecessary context. Quiet mode keeps errors and quality checks.
  Stage/time updates do not establish a frame percentage or time remaining.
- Prepare each input once and reuse its normalized footage, transcript, assets,
  and inspection images unless the input or preparation settings change. Keep
  a short `edit-plan.md` with duration, chapter ranges, relevant files, motion
  cue times, and unresolved findings; reference the full transcript on disk.
- For a revision, read the affected timestamp range and composition, then patch
  only the relevant caption beats, chapter, or CSS rules. Preserve unrelated
  authored work. Update root hosts/durations only when the change needs it.
  Shared CSS or timing changes require inspecting every affected scene.
- During iteration, snapshot around changed cues and inspect their transitions.
  `verify` still runs the full check; its time list selects snapshots only.
  For declarative plans, keep `edit-plan.json` as the source of truth and
  recompile after edits; `audit` reports `compile_stale` when the generated HTML
  or manifest no longer matches the plan. For hand-authored edits, patch only
  the affected files. Before final delivery, audit, verify, and visually review
  every scene and transition, including face/caption clearance, then render and
  check the output metadata.
- Summarize changed files, results, open warnings, and output paths. Avoid
  repeating full transcripts, HTML, and reports in chat. Report actual token
  usage only if the host exposes it; do not promise a fixed percentage saving.

## Example and efficient iteration

```text
python "<skill_dir>/scripts/reel.py" sample "<new_demo_work_dir>"
python "<skill_dir>/scripts/reel.py" verify "<new_demo_work_dir>" "0.2,2,4.5,7.5,10.5" --compact
```

The 12-second silent demo uses a placeholder presenter, local stickers, an
explicitly labeled example card, and sample captions. No personal footage is
included. Generated projects contain their own assets and do not depend on the
skill's installation path.

Prepare footage once; reuse it while editing HTML. Inspect targeted snapshots
before full renders. Keep fonts/GSAP local. Runtime depends on hardware and agent
media capabilities; do not promise a fixed editing speed.
