# Reporting coding-agent compatibility

Use the [agent compatibility issue template](https://github.com/aliibtisam1001/reel-editor-skill/issues/new?template=agent_compatibility.md)
to report a success, failure, or partial result. One report should identify one
agent version, operating system, and skill release/commit. A CLI test alone does
not establish that the agent discovers the skill or can author an edit.

## 1. Record the environment

- [ ] Record the test date, OS/version, coding agent/version, and local/remote/cloud mode.
- [ ] Record the skill version and whether you used the public release ZIP or a clone.
- [ ] Record Python, Node.js, npm, FFmpeg, and FFprobe versions.
- [ ] State whether speech comes from direct audio inspection, a timed transcript, or local ASR.

## 2. Install independently

- [ ] Download the [released skill ZIP](https://github.com/aliibtisam1001/reel-editor-skill/releases/download/v1.0.5/reel-editor-skill-1.0.5.zip) into a new folder.
- [ ] Copy the complete `reel-editor/` directory into the agent's documented skill location.
- [ ] Keep `SKILL.md`, scripts, references, resources, manifests, and licenses together.
- [ ] Use a separate video workspace without the original repository or other reel projects.
- [ ] Record whether existing dependencies/caches were reused. Do not call it a fresh dependency install if they were.

Follow the [README setup steps](../README.md#option-b-install-it-as-a-skill-in-another-agent).
Replace `<skill_dir>` with the installed skill's absolute path:

```sh
python "<skill_dir>/scripts/reel.py" setup
python "<skill_dir>/scripts/reel.py" doctor
```

Report the actual output. Do not mark setup as passed if `doctor` reports a
missing prerequisite. Initial dependency/browser downloads need internet access.

## 3. Test the agent separately from the CLI

- [ ] Record the steps used to reload skills or start a new agent session.
- [ ] Record whether the agent discovers `reel-editor` automatically.
- [ ] Test an explicit prompt asking it to read `<skill_dir>/SKILL.md` and its references.
- [ ] Confirm the agent can read media and write files/run commands in the chosen workspace.

Automatic discovery and explicit loading are separate results. An explicit
prompt can work even when automatic discovery does not. A remote/cloud agent
needs the skill, prerequisites, and media inside its own execution environment.

## 4. Run the bundled sample

Use new absolute work/output paths, then run:

```sh
python "<skill_dir>/scripts/reel.py" sample "<work_dir>"
python "<skill_dir>/scripts/reel.py" verify "<work_dir>" "0.2,2,4.5,7.5,10.5"
python "<skill_dir>/scripts/reel.py" render "<work_dir>" "<output.mp4>"
```

- [ ] Review `check-report.json`, including errors and warnings.
- [ ] Open the contact sheet in `<work_dir>/hf_app/snapshots/` and inspect the export.
- [ ] Confirm the sample renders at 1080 x 1920 and 30 fps.

This sample is a 12-second silent demonstration with fictional text. Passing it
checks the local render pipeline, not speech transcription or agent editing.

## 5. Test a spoken edit when possible

- [ ] Use a short video you have permission to process; disclose synthetic fixtures.
- [ ] Give the agent the input path and new work/output paths, using the README prompt.
- [ ] Confirm the transcript/captions match the actual speech or supplied timed transcript.
- [ ] Check phrase-timed zooms and animated captions/reveals, including face/microphone clearance.
- [ ] Inspect snapshots and the exported video, not just successful command exit codes.
- [ ] Report output dimensions, frame rate, duration, loudness, warnings, and any workaround.

The target is 1080 x 1920, 30 fps, with speech near -14 LUFS. If speech access or
transcription is unavailable, report that limitation and leave the spoken-edit
steps untested. Do not infer success from the silent sample.

## 6. Share a precise report

Use **Passed**, **Failed**, **Partial**, or **Not tested** for each check. Include
enough redacted command output and reproduction steps to support the result.
Public logs and attachments must exclude secrets, private transcripts, personal
paths, and private media. Do not commit recordings, renders, or snapshots to the
repository. Link any shareable issue attachments instead.
