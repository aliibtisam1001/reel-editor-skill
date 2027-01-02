# Demo walkthrough

This guide reproduces the bundled sample from the public skill ZIP. The sample lasts 12 seconds and has no sound. Its presenter and captions are fictional. You do not need personal footage or another project folder.

## Before you start

Install Python 3.10 or newer, Node.js 22.19 or newer, and FFmpeg with FFprobe on PATH. Download the [v1.0.5 skill ZIP](https://github.com/aliibtisam1001/reel-editor-skill/releases/download/v1.0.5/reel-editor-skill-1.0.5.zip) and extract it. The ZIP contains a `reel-editor/` folder. Confirm that `SKILL.md` sits directly inside that folder.

In the commands below, replace `<skill_dir>` with the absolute path to the extracted `reel-editor/` folder. Replace `<work_dir>` and `<output.mp4>` with new absolute paths in a workspace you can write to. Keep each path in quotes when it contains spaces. If your system uses `python3`, substitute it for `python` throughout this guide.

## Set up and check the tools

```bash
python "<skill_dir>/scripts/reel.py" setup
python "<skill_dir>/scripts/reel.py" doctor
```

Setup installs the pinned HyperFrames CLI inside the skill folder, so that folder must be writable. Check that doctor reports `"ok": true`. Resolve anything doctor reports as missing before you continue.

## Create the sample project

```bash
python "<skill_dir>/scripts/reel.py" sample "<work_dir>"
```

This copies the fictional sample project into `<work_dir>/hf_app`. The copied project is the composition that the next commands check and render.

## Verify the sample

```bash
python "<skill_dir>/scripts/reel.py" verify "<work_dir>" "0.2,2,4.5,7.5,10.5"
```

Verify runs HyperFrames validation and reports lint, runtime, layout, and contrast results. Check the report to see which additional checks ran; inspect motion visually. It writes `<work_dir>/check-report.json` and captures snapshots under `<work_dir>/hf_app/snapshots/`. Open the contact sheet in that snapshots folder and inspect every frame. Look for clipped captions, overlapping text, empty frames, and a presenter who sits outside the frame. If you change the composition, run verify again and inspect the new contact sheet.

## Render the sample

```bash
python "<skill_dir>/scripts/reel.py" render "<work_dir>" "<output.mp4>"
```

Open the MP4 at the output path you chose. Check the start, middle, and end. The picture should be 1080 x 1920 at 30 fps, the captions should stay readable, and the zooms and animations should play without blank frames. Silence is expected because the bundled sample has no spoken audio. The render also writes `<work_dir>/render-report.json`, which confirms the output dimensions and frame rate.

## Expected files

1. `<work_dir>/hf_app/` contains the copied sample project.
2. `<work_dir>/check-report.json` contains the verify report.
3. `<work_dir>/hf_app/snapshots/` contains the snapshots and contact sheet from verify.
4. `<work_dir>/render-report.json` contains the render report.
5. The MP4 appears at the output path you chose.

Keep generated videos, recordings, and snapshots out of Git.

## Limits of this demo

This sample does not prove that a real speech edit will work. A real edit needs inspection of the actual media or a timed transcript, plus compositions authored for that speech. This guide makes no claim about render speed or hardware. Report timing or hardware details only when you measured them yourself.

Share only material you have permission to share. Redact secrets, private paths, private transcripts, and personal media from any report. See the [contributing guide](../CONTRIBUTING.md) before you open a pull request.
