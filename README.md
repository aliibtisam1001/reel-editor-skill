# Reel Editor Skill

[![Tests](https://github.com/aliibtisam1001/reel-editor-skill/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/aliibtisam1001/reel-editor-skill/actions/workflows/tests.yml)

A portable AI-agent skill that turns talking-head videos into vertical reels with
animated titles, short captions, highlighted words, lists, and graphics.

The agent understands the speech and writes the edit. The Python helper prepares
the footage, checks the layout, and renders the MP4.

**[Download the v1.0.0 skill ZIP](https://github.com/aliibtisam1001/reel-editor-skill/releases/download/v1.0.0/reel-editor-skill-1.0.0.zip)** (~165 KB) · [Release notes](https://github.com/aliibtisam1001/reel-editor-skill/releases/tag/v1.0.0)

Extract the ZIP and follow the [standalone skill setup](#option-b-install-it-as-a-skill-in-another-agent) below.

**Output target:** 1080 x 1920, 30 fps, speech near -14 LUFS.

**Motion is included by default:** an ordinary reel-edit request tells the agent
to add subtle punch-in zooms, animated captions, and graphic/list reveals timed
to the speech. Users do not need to request these separately. The agent adapts
the pacing to the words and framing, and respects requests for minimal motion.

## 1. Install the required software

| Software | Required version | Check installation |
| --- | --- | --- |
| [Python](https://www.python.org/downloads/) | 3.10 or newer | `python --version` |
| [Node.js](https://nodejs.org/) with npm | 22.19 or newer | `node --version` and `npm --version` |
| [FFmpeg](https://ffmpeg.org/download.html), including FFprobe | Available on PATH | `ffmpeg -version` and `ffprobe -version` |

On Windows, enable **Add Python to PATH** in the Python installer. Make sure the
folder containing `ffmpeg` and `ffprobe` is also on PATH. Reopen your terminal
after installation. If your system uses `python3`, substitute it for `python`
throughout this guide. On macOS, see the [tested Homebrew setup](docs/MACOS.md) and substitute `python3.12` for `python`.

The agent needs local file access and permission to run commands. For speech,
it needs audio-inspection tools, a timed transcript, or a local transcription
model. A chat-only LLM without those execution tools cannot run the editor.

## 2. Choose how to use it

### Option A: Open the cloned repository

Clone the repository:

```sh
git clone "https://github.com/aliibtisam1001/reel-editor-skill.git"
cd reel-editor-skill
npm install
python .agents/skills/reel-editor/scripts/reel.py doctor
```

If you downloaded the repository as a ZIP, extract it, open a terminal inside
the extracted repository folder, and run the last two commands.

Check that `doctor` reports `"ok": true`. `doctor` also includes a `next_steps`
list with setup hints for missing or unsupported Node.js, FFmpeg, FFprobe, the
pinned HyperFrames CLI, or an incomplete skill bundle; the list is empty when
`ok` is true. Then open this folder in your coding agent and give it this prompt,
replacing the video path:

```text
Read .agents/skills/reel-editor/SKILL.md and use it to edit my video:
"/absolute/path/to/my-video.mov"

Keep the work in reel_work/my-video and save the final MP4 in renders/.
```

For Windows, use your video's full Windows path inside the quotes.

### Option B: Install it as a skill in another agent

1. Download the [v1.0.0 skill ZIP](https://github.com/aliibtisam1001/reel-editor-skill/releases/download/v1.0.0/reel-editor-skill-1.0.0.zip), extract it, and copy the included `reel-editor/` folder
   into your agent's skill location. If using a clone instead, copy
   `.agents/skills/reel-editor/`. Copy the entire folder, including `SKILL.md`,
   `scripts/`, `references/`, `resources/`, `LICENSE`, `package.json`, and
   `package-lock.json`.
2. Choose one installation location from your agent's documentation. These are
   project-level examples, relative to the root of **your video project**:

   | Coding agent | Copy the folder to | Installation documentation |
   | --- | --- | --- |
   | Claude Code | `.claude/skills/reel-editor/` | [Claude Code skills](https://code.claude.com/docs/en/skills) |
   | Cursor | `.cursor/skills/reel-editor/` | [Cursor skills](https://cursor.com/docs/context/skills) |
   | GitHub Copilot in VS Code agent mode | `.github/skills/reel-editor/` | [Copilot skills](https://docs.github.com/en/copilot/how-tos/copilot-on-github/customize-copilot/customize-cloud-agent/add-skills) |

   For other agents, use their documented skill directory. If skill discovery
   is unavailable, keep the folder in any writable location and ask the agent
   to read its `SKILL.md` explicitly. These directory examples follow the linked
   documentation; their installation interfaces were not part of our test.
3. Confirm that `SKILL.md` is directly inside the installed `reel-editor/`
   folder, with no extra `reel-editor/reel-editor/` nesting. Replace
   `<skill_dir>` below with that folder's **absolute path**, then run these
   commands from any terminal directory:

   ```sh
   python "<skill_dir>/scripts/reel.py" setup
   python "<skill_dir>/scripts/reel.py" doctor
   ```

   `setup` installs the pinned Hyperframes CLI inside the skill folder. Check
   that `doctor` reports `"ok": true`. On Windows, a path such as
   `C:/Videos/my-project/.claude/skills/reel-editor` works inside the quotes.
4. Open your video project in the agent and start a new session or reload skills
   as required by that agent. Use this prompt with your own absolute paths:

   ```text
   Read "<skill_dir>/SKILL.md" and follow its references to edit my video:
   "<absolute-path-to-my-video.mov>"

   Keep the work in "<absolute-path-to-a-new-work-directory>" and save the
   final MP4 to "<absolute-path-to-a-new-output.mp4>".
   ```

   The skill includes speech-timed zooms and animations by default. Give the
   agent access to the input video, work/output directories, and installed
   skill. If it cannot inspect speech, provide a timed transcript or use the
   optional local transcription workflow described in `SKILL.md`.

The copied skill is self-contained; it does not need the rest of this repository
or the author's `scraping` folder or original reel projects. Use a writable
installation location. Initial dependency and browser downloads need internet
access; subsequent edits use the installed local assets and tools.

**Use either installation option. You do not need to install both.**

### Tested standalone installation

The public **v1.0.0 release ZIP** passed a standalone test on Windows, extracted
into a new folder outside the original workspace. The test used an empty npm
cache, isolated process profile/cache settings, the skill-local Hyperframes
installation, and a freshly downloaded browser. No original reel projects or
files from `scraping` were used as inputs.

| Check | Result |
| --- | --- |
| Download, extract, `setup`, and `doctor` | Passed |
| Bundled sample: create, browser verification, and render | Passed |
| Original synthetic speech video: preparation and agent-authored captions, zooms, and animations | Passed |
| Copy the authored project to a different folder containing spaces, then render | Passed |
| Spoken output | 1080 x 1920, 30 fps, 10.7 seconds; stereo AAC at 48 kHz; -14.5 LUFS |

Test prerequisites were Python 3.12.10, Node.js 26.13.1, and FFmpeg 9.1 on an
existing Windows installation; this was not a fresh operating-system VM. Codex
followed the downloaded skill using synthetic speech and a supplied phrase-timed
transcript. Other agents' discovery interfaces, optional ASR installation, and
real-human face detection were not tested. The speech edit had one reviewed
caption-density advisory and no runtime, layout, or contrast errors.

## 3. What happens when you request an edit

1. **Prepare:** FFmpeg converts the footage to vertical SDR video, prepares
   stereo audio toward -14 LUFS, and extracts audio and frame grids.
2. **Edit:** The agent inspects the speech and framing, then writes timed
   captions, animated titles, chapter graphics, and speech-timed punch-in zooms
   and emphasis cues automatically as part of the edit.
3. **Check:** Hyperframes checks the compositions and captures contact sheets
   for the agent to inspect and correct.
4. **Render:** The helper exports an MP4 and reports its dimensions, frame rate,
   duration, and measured loudness.

`reel.py` alone does not invent a custom edit or transcribe speech. Its speech
energy file is not a transcript. See
[SKILL.md](.agents/skills/reel-editor/SKILL.md) for the optional local Whisper
command when the agent cannot inspect audio directly.

## Try it without your own video

For a step by step version with expected files and safety notes, see the [demo walkthrough](docs/DEMO_WALKTHROUGH.md).

After setup, test your standalone installation from any working directory.
Replace `<skill_dir>` with the installed skill's absolute path, and `<work_dir>`
and `<output.mp4>` with **new absolute paths** in your video workspace:

```sh
python "<skill_dir>/scripts/reel.py" sample "<work_dir>"
python "<skill_dir>/scripts/reel.py" verify "<work_dir>" "0.2,2,4.5,7.5,10.5"
python "<skill_dir>/scripts/reel.py" render "<work_dir>" "<output.mp4>"
```

This creates a 12-second silent demonstration with fictional captions and a
placeholder presenter. Expect `check-report.json`, snapshots under
`<work_dir>/hf_app/snapshots/`, and a `render-report.json` confirming the output
dimensions and frame rate. Silent audio is expected for this sample.

For a cloned repository, `<skill_dir>` is its `.agents/skills/reel-editor`
directory; you can use `reel_work/sample` and `renders/sample.mp4` as relative
work/output paths when running from the repository root. Choose new paths when
running it again; existing projects and output files are preserved.

If setup cannot find Python, Node.js, FFmpeg, or FFprobe, fix PATH and reopen the
terminal. If `doctor` still reports a missing Hyperframes CLI, rerun `setup` in a
writable skill directory with internet access. First browser use may also need a
download. If the agent does not load the skill, use the explicit `SKILL.md`
prompt above and confirm that it can execute local commands.

## Useful notes

- Hyperframes is pinned to **0.10.65**. Python uses only its standard library.
- Local rendering needs no API key or paid model. Dependency installation and
  first use of the browser or optional transcription model may need downloads.
- Fonts, GSAP, stickers, and templates are bundled locally. No CDN is needed for
  those assets. Other languages may require additional local fonts.
- Automatic skill discovery and media support depend on the agent. Editing speed
  depends on hardware, video length, and the agent's tools.
- Working media, renders, snapshots, dependencies, and Hyperframes history are
  ignored by Git. The lightweight source example is in `examples/sample-reel/`.
- For development, run `python -m unittest discover -s tests`. After composition
  changes, check the sample and inspect its snapshots before rendering.

Dependency notices are in
[THIRD_PARTY_NOTICES.md](.agents/skills/reel-editor/resources/THIRD_PARTY_NOTICES.md).
The project's own code, documentation, and templates are under the [MIT
License](LICENSE). Bundled fonts and GSAP retain their own licenses and notices.

## Contributing and publishing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development checks and
[GITHUB_SETUP.md](GITHUB_SETUP.md) for repository name, description, topics,
creation settings, and push commands.

New contributors can pick a [small starter task](docs/GOOD_FIRST_ISSUES.md),
follow the [agent compatibility checklist](docs/AGENT_COMPATIBILITY.md), or
[open an issue](https://github.com/aliibtisam1001/reel-editor-skill/issues/new/choose)
using the bug, feature, or compatibility template. Reports from other coding
agents are welcome, including failures and partial results.

Five new starter issues are available:

- [#7: Verify GitHub Copilot for VS Code compatibility](https://github.com/aliibtisam1001/reel-editor-skill/issues/7).
- [#8: Document a tested Ubuntu standalone setup](https://github.com/aliibtisam1001/reel-editor-skill/issues/8).
- [#9: Test installed paths with spaces and Unicode](https://github.com/aliibtisam1001/reel-editor-skill/issues/9).
- [#10: Document editing with a supplied timed transcript](https://github.com/aliibtisam1001/reel-editor-skill/issues/10).
- [#11: Add actionable setup hints to doctor output](https://github.com/aliibtisam1001/reel-editor-skill/issues/11).

All five are labeled `good first issue` and `help wanted`. Follow the issue links
for current status, or read the [starter-task page](docs/GOOD_FIRST_ISSUES.md) for
scope, acceptance criteria, the existing compatibility tasks, and completed work.

Build an installable skill archive with:

```sh
python scripts/package_skill.py
```

This writes `dist/reel-editor-skill-1.0.0.zip`, containing the `reel-editor/`
skill folder with instructions, scripts, local assets, manifests, and licenses.
Dependencies, personal media, caches, and test work are excluded. Extract it
into a supported agent's skill location, then run its `setup` command. The
archive builder is also available as `npm run package:skill`.

The GitHub workflow runs the regression suite on Linux and Windows with Python
3.10 and 3.12, and checks that the skill archive builds. CI installs FFmpeg on
both operating systems and verifies that FFmpeg and FFprobe are available before
running the tests, including the audio normalization check. Browser rendering
and ASR are separate local checks. Hosted CI results appear only after pushing.
