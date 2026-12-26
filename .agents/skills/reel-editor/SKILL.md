---
name: reel-editor
description: Edit supplied talking-head footage into vertical reels with automatic speech-timed punch-in zooms, animated hooks, short captions, progressive lists, and cards using a local Hyperframes workflow. Use when asked to edit or render a reel from a video file.
---

# Reel Editor

Target: 1080x1920, 30 fps, speech near -14 LUFS. Read the
[style sheet](references/reel-style-sheet.md) and
[composition patterns](references/hyperframes-patterns.md) before authoring.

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

```text
python "<skill_dir>/scripts/reel.py" doctor
python "<skill_dir>/scripts/reel.py" setup
```

`doctor` includes a `next_steps` list with setup hints for missing or
unsupported prerequisites; it is empty when `ok` is true.

Run setup only if the pinned Hyperframes CLI is missing. It installs npm
dependencies locally inside this skill, without changing global agent settings.
First browser use and optional speech models may require downloads. Use the
host's normal permission flow for processes, downloads, and media access.

## Editing workflow

1. Prepare the local input into a NEW work directory in the user's workspace:

   ```text
   python "<skill_dir>/scripts/reel.py" prep "<input_video>" "<work_dir>"
   ```

   Read the JSON response and `prep.json`. Preparation normalizes media, copies
   all required assets into `hf_app`, and creates a footage-only `index.html`.
   It also creates `frames/grid.png`, `frames/measure_grid.png`, and, for sources
   with audio, `audio.mp3` and `speech_timeline.txt`. Existing projects are
   preserved; use a new work directory when preparing again.
   For a remote link, obtain a local file through an available authorized
   connector first; there is no requirement for a particular downloader.

2. Inspect the full frame grid and listen to the speech with the host's media
   tools. Measure the head/mic bounds including punch-ins. The silence/energy
   file is NOT a transcript. If audio input is unsupported, use a supplied timed
   transcript or local ASR. The CLI path comes from doctor:

   ```text
   node "<hyperframes_cli_path>" transcribe "<work_dir>/audio.mp3" --dir "<work_dir>/hf_app" --engine whisper --language en --model small.en --json
   ```

   Select the actual language/model. First ASR use may download its runtime and
   model. Do not infer words from energy bars. If neither speech inspection nor
   transcription is available, explain the missing capability and request a
   timed transcript or the relevant access.

3. Author the root hosts, chapter files, and accurate captions. Study the
   working HTML in `resources/template/`. The example text is fictional and
   must not become the user's captions. Match the root duration to `prep.json`.
   Keep graphics above the head, captions clear of the face/mic, and review
   platform safe-zone findings. `reel.py` prepares, checks, and renders; the
   agent chooses the edit and writes the compositions, including the default
   speech-timed zooms and animations above. Place cues at observed speech times,
   not at the demonstration template's arbitrary timestamps.

4. Check the edit and inspect the actual snapshots:

   ```text
   python "<skill_dir>/scripts/reel.py" verify "<work_dir>" "0.2,2.5,6.5"
   ```

   Choose times covering every scene and transition, all below the duration.
   Omit times for start/middle/end snapshots. Read `check-report.json` and open
   `hf_app/snapshots/contact-sheet*.jpg`. Fix errors and review warnings,
   particularly face overlap, safe zones, contrast, and closing holds.
   Confirm that zooms and reveals match the actual spoken phrases and that
   animated captions remain readable at their peak scale.
   Recheck after HTML/CSS/timing changes; lint alone does not establish quality.

5. Render to a NEW output filename:

   ```text
   python "<skill_dir>/scripts/reel.py" render "<work_dir>" "<output.mp4>"
   ```

   Wait for completion. Confirm reported dimensions, fps, duration, and measured
   speech loudness near -14 LUFS. Report deviations honestly. Loudness measured
   is different from audio listened to. Return the output path.

## Example and efficient iteration

```text
python "<skill_dir>/scripts/reel.py" sample "<new_demo_work_dir>"
python "<skill_dir>/scripts/reel.py" verify "<new_demo_work_dir>" "0.2,2,4.5,7.5,10.5"
```

The 12-second silent demo uses a placeholder presenter, local stickers, an
explicitly labeled example card, and sample captions. No personal footage is
included. Generated projects contain their own assets and do not depend on the
skill's installation path.

Prepare footage once; reuse it while editing HTML. Inspect targeted snapshots
before full renders. Keep fonts/GSAP local. Runtime depends on hardware and agent
media capabilities; do not promise a fixed editing speed.
