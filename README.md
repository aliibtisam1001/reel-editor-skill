# Reel Editor Skill

[![Tests](https://github.com/aliibtisam1001/reel-editor-skill/actions/workflows/tests.yml/badge.svg?branch=main&event=push)](https://github.com/aliibtisam1001/reel-editor-skill/actions/workflows/tests.yml)

A portable AI-agent skill that turns talking-head videos into vertical reels with
animated titles, short captions, highlighted words, lists, and graphics.

The agent understands the speech and writes the edit. The Python helper prepares
the footage, checks the layout, and renders the MP4.

**[Download the v1.0.5 skill ZIP](https://github.com/aliibtisam1001/reel-editor-skill/releases/download/v1.0.5/reel-editor-skill-1.0.5.zip)** (~229 KB) · [Release notes](https://github.com/aliibtisam1001/reel-editor-skill/releases/tag/v1.0.5)

Extract the ZIP and follow the [standalone skill setup](#option-b-install-it-as-a-skill-in-another-agent) below.

v1.0.5 adds plain-text SRT import/export, a standalone version command, safer
malformed-plan checks, caption/card overlap warnings, and a runnable edit-plan
example. Speech-timed motion, preparation/render progress, and optional face-aware
framing remain included.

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
throughout this guide. On macOS, see the [tested Homebrew setup](docs/MACOS.md)
and substitute `python3.12` for `python`. On Ubuntu, see the
[tested Ubuntu setup](docs/LINUX.md).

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
python .agents/skills/reel-editor/scripts/reel.py --version
python .agents/skills/reel-editor/scripts/reel.py doctor
```

Use `--version` to print the installed skill version and exit. It reads the
version from the skill directory's `package.json` without checking external tools.
This command is included in v1.0.5 and newer.

If you downloaded the repository as a ZIP, extract it, open a terminal inside
the extracted repository folder, and run:

```sh
npm install
python .agents/skills/reel-editor/scripts/reel.py --version
python .agents/skills/reel-editor/scripts/reel.py doctor
```

Check that `doctor` reports `"ok": true`. `doctor` also includes a `next_steps`
list with setup hints for missing or unsupported Node.js, FFmpeg, FFprobe, the
pinned HyperFrames CLI, or an incomplete skill bundle; the list is empty when
`ok` is true. The `next_steps` field is included in v1.0.1 and newer. Then open
this folder in your coding agent and give it this prompt, replacing the video
path:

```text
Read .agents/skills/reel-editor/SKILL.md and use it to edit my video:
"/absolute/path/to/my-video.mov"

Keep the work in reel_work/my-video and save the final MP4 in renders/.
```

For Windows, use your video's full Windows path inside the quotes.

### Option B: Install it as a skill in another agent

1. Download the [v1.0.5 skill ZIP](https://github.com/aliibtisam1001/reel-editor-skill/releases/download/v1.0.5/reel-editor-skill-1.0.5.zip), extract it, and copy the included `reel-editor/` folder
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

**v1.0.5 ZIP check:** The exact 40-file ZIP passed installation in an
independent Windows project folder with an empty npm cache. `setup` installed
Hyperframes 0.10.65 inside the extracted skill, and `doctor` reported `ok: true`
with no next steps. `--version` printed `reel-editor 1.0.5`, and SRT caption
export passed with an empty PATH, without Node or FFmpeg.

The bundled silent sample passed browser verification with zero lint, runtime,
or layout errors and all 25 contrast checks passing. Its contact sheet was
inspected, and it rendered at 1080 x 1920, 30 fps, for 12 seconds. All 110 local
regression tests passed with zero skips.

This check reused installed Python 3.12.10, Node.js 26.13.1, FFmpeg/FFprobe 9.1,
and Google Chrome selected with `HYPERFRAMES_BROWSER_PATH`. Hyperframes
configuration/cache and npm cache were separate from the normal profile.
This was not a fresh OS or another agent's discovery test. Automatic browser
download, a new spoken edit, optional ASR, and actual OpenCV face detection
were not retested for v1.0.5.

**Earlier v1.0.4 ZIP check:** The exact 39-file ZIP passed installation in a new Windows
project folder outside this repository, with an empty npm cache. `setup`
installed the pinned skill-local CLI, and `doctor` reported ready. The test used
separate Hyperframes configuration/cache directories and preserved the normal
Windows profile for Chrome.

A synthetic spoken input with supplied face boxes and a phrase-timed transcript
passed preparation, `faces`, `plan init`, compilation, transcript audit, full
browser verification, and rendering. Output was 1080 x 1920, 30 fps, 16.2 seconds,
at -14.3 LUFS. The bundled silent sample also passed browser verification and a
12-second render. Contact sheets were inspected; the spoken edit had one reviewed
timeline-density advisory and no runtime, layout, contrast, or geometry errors.
Progress stayed on stderr, JSON remained parseable on stdout, and `--quiet`
suppressed progress. All 76 local regression tests passed with zero skips.

The test reused installed Python 3.12.10, Node.js 26.13.1, FFmpeg/FFprobe 9.1,
and Google Chrome selected with `HYPERFRAMES_BROWSER_PATH`. It used synthetic
speech from the repository's eval fixture generator; no original reel projects
or personal footage were needed. Other agents' discovery interfaces, automatic
browser download, optional ASR, and actual OpenCV face detection were not tested.

**Earlier v1.0.3 ZIP check:** The exact ZIP passed installation in a new Windows
folder outside this repository, with a fresh application profile and empty npm
cache. `setup` installed the pinned skill-local CLI, and `doctor` reported ready.
Compact preparation passed on a synthetic silent input. The bundled sample
passed full browser verification and compact rendering at 1080 x 1920, 30 fps,
for 12 seconds. Complete reports were retained on disk, and all 30 packaged
files and reference links were checked.

The test used existing Python/Node.js, FFmpeg/FFprobe, and installed Google Chrome
selected with `HYPERFRAMES_BROWSER_PATH`. Other agents' discovery interfaces,
automatic browser download, optional ASR, and a new spoken edit were not retested
for v1.0.3.

**Earlier v1.0.2 ZIP check:** The ZIP passed installation in a new Windows folder
outside this repository, using a fresh application profile and empty npm cache.
`setup` installed the skill-local CLI, and `doctor` reported `ok: true` with no
next steps. Sample creation, full browser verification, and a 12-second silent
1080 x 1920 / 30 fps render passed. All 30 packaged files and the bundled
transcript-guide links were checked.

The test used existing Python 3.12.10, Node.js 26.13.1, FFmpeg/FFprobe 9.1,
and Google Chrome selected with `HYPERFRAMES_BROWSER_PATH` on an existing
Windows installation. Other agents' discovery interfaces, automatic browser
download, optional ASR, and a new spoken edit were not retested for v1.0.2.

**Earlier v1.0.1 ZIP check:** The packaged skill passed installation in a fresh Windows
temporary folder outside this repository, with empty npm/application caches.
`doctor` supplied setup hints before installation and reported `ok: true` with
`next_steps: []` afterward, using the skill-local CLI. Sample creation, browser
verification, and rendering passed; the silent demo exported at 1080 x 1920,
30 fps, for 12 seconds. Python, Node.js, and FFmpeg/FFprobe were installed
prerequisites; this was not a fresh OS or another agent's UI test. ASR and a new
spoken edit were not tested for this release.

#### Earlier v1.0.0 spoken-edit check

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
   stereo audio toward -14 LUFS, and extracts audio and frame grids. Optional
   face-aware framing can center the crop on a supplied/detected subject.
2. **Edit:** The agent inspects the speech and framing, then writes timed
   captions, animated titles, chapter graphics, and speech-timed punch-in zooms
   and emphasis cues automatically as part of the edit. It may author the HTML
   directly or write a declarative `edit-plan.json` and compile it.
3. **Check:** Semantic/static `audit` checks plans or hand-authored HTML;
   Hyperframes checks the compositions and captures contact sheets for the agent
   to inspect and correct.
4. **Render:** The helper exports an MP4 and reports its dimensions, frame rate,
   duration, and measured loudness.

`reel.py` alone does not invent a custom edit or transcribe speech. Its speech
energy file is not a transcript. See
[SKILL.md](.agents/skills/reel-editor/SKILL.md) for the optional local Whisper
command when the agent cannot inspect audio directly.

For editing from a supplied transcript, see the
[timed transcript guide](.agents/skills/reel-editor/references/timed-transcript.md).
It includes a prompt, timing checks against `prep.json`, and visual-review
steps for captions and graphics. The agent reads the transcript and authors
the edit.

The guide and explicit caption-overlap reminder are included in v1.0.2.

### Optional declarative edit plans

Instead of hand-authoring every HTML/GSAP timeline, you can describe the edit in
a version 1 `edit-plan.json` (chapters, caption beats, zooms) and let the helper
compile deterministic compositions using the bundled template:

```sh
python "<skill_dir>/scripts/reel.py" plan init "<work_dir>" --transcript "<transcript>"
python "<skill_dir>/scripts/reel.py" compile "<work_dir>" --compact
python "<skill_dir>/scripts/reel.py" audit "<work_dir>" --transcript "<transcript>" --compact
```

Starting with v1.0.5, `--transcript` also accepts plain-text `.srt` files. Cue
boundaries are preserved; timings within split cues are estimates. See the
[SRT example and format](.agents/skills/reel-editor/references/timed-transcript.md#plain-text-srt).

Starting with v1.0.5, export caption beats from an existing plan as a UTF-8 subtitle
sidecar without preparing or rendering media:

```sh
python "<skill_dir>/scripts/reel.py" plan export-srt "<work_dir>" "<output.srt>" --compact
```

The command requires an existing output directory and protects an existing file
unless `--force` is given. It validates captions and timing before writing;
timestamps round to the nearest millisecond, with half milliseconds rounding up.
It needs only Python. See the [SRT export guide](.agents/skills/reel-editor/references/edit-plan.md#export-a-subtitle-sidecar)
for validation and filesystem limits. The export command is included in the
v1.0.5 skill ZIP.

For a complete edit in v1.0.5 or newer without supplying footage, follow the
[12-second walkthrough](.agents/skills/reel-editor/references/edit-plan.md#try-a-12-second-edit)
with the [example plan](.agents/skills/reel-editor/resources/examples/minimal-edit-plan.json).
It uses an FFmpeg-drawn square and fictional captions.

The schema is `resources/edit-plan.schema.json`; the rules, asset restrictions,
overwrite protection (`.reel-generated.json`, `--force`), and stable audit
finding codes are documented in the
[edit-plan guide](.agents/skills/reel-editor/references/edit-plan.md). Hand-
authored HTML projects remain fully supported and can also run `audit`. Use
`--compact` for concise JSON while full `compile-report.json` and
`audit-report.json` stay on disk. `audit` checks local references, unsafe paths,
nondeterministic/timer/network JS, timeline targets and bounds, host tracks,
caption semantics, plan/compiled consistency, and (with `--transcript`) caption
wording/timing against phrase or word-level speech timings.

### Optional silence removal

Ask the agent to remove long pauses, or run the steps yourself:

```sh
python "<skill_dir>/scripts/reel.py" cuts plan "<video>" "<cuts.json>"
python "<skill_dir>/scripts/reel.py" cuts retime "<cuts.json>" "<transcript>" "<new_transcript>"
python "<skill_dir>/scripts/reel.py" prep "<video>" "<work_dir>" --cuts "<cuts.json>" --compact
```

`cuts plan` proposes the segments to keep without changing the video, so they can
be reviewed or edited first. `cuts retime` shifts an existing transcript to match;
skip it if there is none. Without `--cuts`, `prep` keeps the whole video. This is
in the current source, not the v1.0.5 ZIP. See the
[silence-cuts guide](.agents/skills/reel-editor/references/silence-cuts.md).

### Optional face-aware framing and geometry checks

Default preparation keeps the original center crop. Opt in with:

```sh
python "<skill_dir>/scripts/reel.py" prep "<video>" "<work_dir>" --framing auto --face-boxes "<boxes.json>" --compact
python "<skill_dir>/scripts/reel.py" faces "<work_dir>" --face-boxes "<boxes.json>"
```

`--framing auto` uses supplied boxes or lazy optional
`opencv-python-headless` detection to compute one static 9:16 crop that centers
on the subject and preserves headroom; without either it falls back to center
with a warning. `faces.json` records face/protected heuristic boxes,
`safe_zoom_max` under origin `50% 52%`, and warnings. Both `audit` and `verify`
then include an additive `geometry` section (`checked`, `source`, `errors`,
`warnings`, `findings`); geometry errors gate `verify` only when `checked` is
true. The runtime scripts remain standard-library only, and `doctor` reports
OpenCV as optional. Details and JSON formats are in the
[face-framing guide](.agents/skills/reel-editor/references/face-framing.md).

### Reproducible spoken-edit eval harness

Repository-level `evals/` builds a synthetic spoken clip with `espeak-ng` and
FFmpeg, prepares and compiles a reference edit plan, and scores caption
fidelity, caption timing, motion/pacing, and quality gates into
`eval-report.json` and `eval-report.md`:

```sh
python evals/run_eval.py --out evals/.runs/spoken-tips
python evals/run_eval.py --out evals/.runs/candidate --candidate-plan path/to/edit-plan.json
```

Requires FFmpeg/FFprobe and `espeak-ng` (Linux:
`sudo apt-get install -y espeak-ng`). The harness is not packaged in the skill
archive. See [evals/README.md](evals/README.md) for metrics, gates, negative
controls, and fixture details.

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
download. If that download stalls, set `HYPERFRAMES_BROWSER_PATH` to the
absolute path of an existing Google Chrome installation, then rerun the failed
command. For example, in PowerShell:

```powershell
$env:HYPERFRAMES_BROWSER_PATH = "C:/Program Files/Google/Chrome/Application/chrome.exe"
```

In a macOS/Linux shell, substitute your installed Chrome executable:

```sh
export HYPERFRAMES_BROWSER_PATH="/absolute/path/to/chrome"
```

If the agent does not load the skill, use the explicit `SKILL.md` prompt above
and confirm that it can execute local commands.

## Preparation and render progress (v1.0.4+)

Starting with v1.0.4, the released skill prints preparation/render stages and
elapsed time to stderr,
with a still-running update every 10 seconds while a tool is busy. Browser setup
is part of the render stage. These are stage/time updates, not frame percentages
or estimates of remaining time. Native subprocess output is still captured for
reports and errors. Some coding-agent tools may buffer displayed output.

JSON reports stay on stdout, including when `--compact` is used. To suppress
progress in automated runs, add `--quiet` to `prep` or `render`:

```sh
python "<skill_dir>/scripts/reel.py" render "<work_dir>" "<output.mp4>" --compact --quiet
```

`--quiet` suppresses progress only; errors, exit codes, and quality checks remain
unchanged. These updates are included in the v1.0.4 skill ZIP.

## Token-efficient editing

Starting with v1.0.3, the released skill ZIP supports `--compact` for preparation,
verification, and rendering. The skill also guides the agent to reuse prepared
work and make targeted edits.

```sh
python "<skill_dir>/scripts/reel.py" prep "<input_video>" "<work_dir>" --compact
python "<skill_dir>/scripts/reel.py" verify "<work_dir>" "0.2,2,4.5" --compact
python "<skill_dir>/scripts/reel.py" render "<work_dir>" "<output.mp4>" --compact
```

Compact mode prints concise JSON with a `report_path`. Complete results stay in
`prep.json`, `verify-report.json`, and `render-report.json`; the raw browser
report stays in `check-report.json`. Verification summaries include error and
finding counts, contrast results, browser-skip status, and contact-sheet paths.
Open the detailed report when findings need investigation. Omit `--compact` for
the existing detailed stdout format. Failures still fail and may include detailed
error messages; compact mode does not skip checks or hide findings on disk.

The skill tells agents to reuse preparation outputs, load relevant references,
and patch affected compositions instead of regenerating a whole project.
Snapshot times select frames, not a subset of validation checks. Target changed
cues while iterating, then review every scene before final delivery. Visual
caption/face checks remain required even when verification passes.

These changes reduce repeated context and report output. Actual token savings
and usage reporting depend on the coding agent; the helper does not call an LLM.

## Useful notes

- Hyperframes is pinned to **0.10.65**. Python helper scripts use only the
  standard library; optional `opencv-python-headless` is lazy-loaded only for
  automatic face detection and is never required for `doctor` to report ready.
- Local rendering needs no API key or paid model. Dependency installation and
  first use of the browser or optional transcription model may need downloads.
  The spoken-edit eval harness additionally needs `espeak-ng` locally.
- Fonts, GSAP, stickers, and templates are bundled locally. No CDN is needed for
  those assets. Other languages may require additional local fonts.
- Automatic skill discovery and media support depend on the agent. Editing speed
  depends on hardware, video length, and the agent's tools.
- Working media, renders, snapshots, reports, `faces.json`, `edit-plan.json`,
  eval runs, dependencies, and Hyperframes history are ignored by Git. The
  lightweight source example is in `examples/sample-reel/`.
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

Open starter tasks include:

- [#1: Verify the released ZIP in Claude Code](https://github.com/aliibtisam1001/reel-editor-skill/issues/1).
- [#2: Verify the released ZIP in Cursor](https://github.com/aliibtisam1001/reel-editor-skill/issues/2).

These tasks are labeled `good first issue`. Follow the issue links
for current status, or read the [starter-task page](docs/GOOD_FIRST_ISSUES.md) for
scope, acceptance criteria, the existing compatibility tasks, and completed work.

Completed contributions from [sajjalf23](https://github.com/sajjalf23):
[#9 - Standalone paths with spaces and Unicode](https://github.com/aliibtisam1001/reel-editor-skill/issues/9)
in [PR #14](https://github.com/aliibtisam1001/reel-editor-skill/pull/14), and
[#10 - Supplied timed transcript guide](https://github.com/aliibtisam1001/reel-editor-skill/issues/10)
in [PR #15](https://github.com/aliibtisam1001/reel-editor-skill/pull/15).
Sajjal also added
[#19 - Card/callout overlap warnings](https://github.com/aliibtisam1001/reel-editor-skill/issues/19)
in [PR #26](https://github.com/aliibtisam1001/reel-editor-skill/pull/26), and fixed
[#27 - Malformed-caption audit crashes](https://github.com/aliibtisam1001/reel-editor-skill/issues/27)
in [PR #28](https://github.com/aliibtisam1001/reel-editor-skill/pull/28).
Her [v1.0.1 Copilot/macOS report](https://github.com/aliibtisam1001/reel-editor-skill/issues/7#issuecomment-8120665582)
completes investigations #7 and #13: automatic discovery/activation and the
sample workflow passed using installed Chrome after a browser-download stall.
The [spoken-edit follow-up](https://github.com/aliibtisam1001/reel-editor-skill/issues/7#issuecomment-8121058703)
remains partial because icons obscured captions. These contributor-reported
results cover one recorded environment, not newer release discovery or other
agents; visual review remains required.

Completed contribution from [sarthakshetty94](https://github.com/sarthakshetty94):
[#20 - Malformed closing-chapter cue validation](https://github.com/aliibtisam1001/reel-editor-skill/issues/20)
in [PR #23](https://github.com/aliibtisam1001/reel-editor-skill/pull/23).

Completed contribution from [magixx259](https://github.com/magixx259):
[#18 - Plain-text SRT transcript import](https://github.com/aliibtisam1001/reel-editor-skill/issues/18)
in [PR #24](https://github.com/aliibtisam1001/reel-editor-skill/pull/24).

Completed contribution from [med4ka](https://github.com/med4ka):
[#22 - Complete portable edit-plan example](https://github.com/aliibtisam1001/reel-editor-skill/issues/22)
in [PR #25](https://github.com/aliibtisam1001/reel-editor-skill/pull/25).

Completed contributions from [Mohamed2Elsherbiny](https://github.com/Mohamed2Elsherbiny):
[#16 - Declarative plans, optional face framing, and spoken-edit evals](https://github.com/aliibtisam1001/reel-editor-skill/issues/16)
in [PR #17](https://github.com/aliibtisam1001/reel-editor-skill/pull/17),
[#29 - Malformed-plan audit crashes with face data](https://github.com/aliibtisam1001/reel-editor-skill/issues/29)
in [PR #30](https://github.com/aliibtisam1001/reel-editor-skill/pull/30),
[#21 - Compiler rollback regression](https://github.com/aliibtisam1001/reel-editor-skill/issues/21)
in [PR #31](https://github.com/aliibtisam1001/reel-editor-skill/pull/31), and
[#8 - Ubuntu standalone setup](https://github.com/aliibtisam1001/reel-editor-skill/issues/8)
in [PR #32](https://github.com/aliibtisam1001/reel-editor-skill/pull/32).
The [Ubuntu guide](docs/LINUX.md) records the contributor's CLI-only test of the
public v1.0.4 ZIP, including reused tools/caches and the untested `apt` install.

Completed contribution from [Hasnain006-nain](https://github.com/Hasnain006-nain):
[#33 - Malformed chapter-ID and zoom-start audit crashes](https://github.com/aliibtisam1001/reel-editor-skill/issues/33)
in [PR #34](https://github.com/aliibtisam1001/reel-editor-skill/pull/34).
The current source keeps finding metadata safe for deduplication and sorting,
including face-geometry warnings, with CLI regression coverage for report writing.

Completed contribution from [SAIKRISHNA1329](https://github.com/SAIKRISHNA1329):
[#35 - Standalone installed-skill version](https://github.com/aliibtisam1001/reel-editor-skill/issues/35)
in [PR #37](https://github.com/aliibtisam1001/reel-editor-skill/pull/37).

Completed contribution from [nandu-p](https://github.com/nandu-p):
[#36 - Portable SRT caption export](https://github.com/aliibtisam1001/reel-editor-skill/issues/36)
in [PR #38](https://github.com/aliibtisam1001/reel-editor-skill/pull/38).

The closing-cue validation fix, SRT import/export, runnable edit-plan example,
standalone `--version`, card/callout overlap warnings, and audit crash fixes
are included in the v1.0.5 skill ZIP. Older release assets remain unchanged.

Build an installable skill archive with:

```sh
python scripts/package_skill.py
```

This writes `dist/reel-editor-skill-1.0.5.zip`, containing the `reel-editor/`
skill folder with instructions, scripts, local assets, manifests, and licenses.
Dependencies, personal media, caches, and test work are excluded. Extract it
into a supported agent's skill location, then run its `setup` command. The
archive builder is also available as `npm run package:skill`.

The GitHub workflow runs the regression suite on Linux and Windows with Python
3.10 and 3.12, and checks that the skill archive builds. CI provides FFmpeg,
FFprobe, and `espeak-ng` on both operating systems, and verifies those tools
before running tests, including the audio normalization and eval checks. Browser
rendering and ASR are separate local checks. Hosted CI results appear after pushing.
