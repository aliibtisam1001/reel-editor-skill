# Starter tasks

Pick an [open starter issue](https://github.com/aliibtisam1001/reel-editor-skill/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22)
and comment there to coordinate work. Check the issue's current status before
starting. The latest open tasks (#7-#10) are labeled `good first issue` and
`help wanted`, with `documentation` or `enhancement` labels for their scope.

For a different idea, search
[existing issues](https://github.com/aliibtisam1001/reel-editor-skill/issues)
before opening a [feature or starter-task issue](https://github.com/aliibtisam1001/reel-editor-skill/issues/new?template=feature_request.md)
with your proposed scope. See [CONTRIBUTING.md](../CONTRIBUTING.md) for checks,
pull-request expectations, and rules for keeping the installed skill portable.

## Open starter tasks

### [#1 - Verify the released ZIP in Claude Code](https://github.com/aliibtisam1001/reel-editor-skill/issues/1)

Scope: one actual agent version and one operating system; no editor feature work.

Acceptance criteria:

- Follow the [compatibility checklist](AGENT_COMPATIBILITY.md) with the public ZIP in an independent workspace.
- Report automatic discovery and explicit `SKILL.md` loading separately.
- Run setup, doctor, and the bundled sample through verification and rendering.
- Report versions, evidence, limitations, and any workaround in the issue.

A spoken edit is useful extra coverage, but mark it untested if not performed.
An honest, reproducible failure report also completes this investigation.

### [#2 - Verify the released ZIP in Cursor](https://github.com/aliibtisam1001/reel-editor-skill/issues/2)

Scope: one actual Cursor version and one operating system.

Acceptance criteria:

- Record the installation directory and skill reload/discovery steps actually used.
- Test explicit instruction loading and the complete sample render workflow.
- Report results using the [compatibility checklist](AGENT_COMPATIBILITY.md), separating agent behavior from CLI-only checks.
- Propose a small README correction if documented steps differ from observed behavior.

### [#7 - Verify the released ZIP in GitHub Copilot for VS Code](https://github.com/aliibtisam1001/reel-editor-skill/issues/7)

Scope: one VS Code/Copilot agent-mode environment and one operating system.

Acceptance criteria:

- Install the public ZIP in a workspace independent of the original repository.
- Record VS Code/Copilot versions, OS, local/remote mode, prerequisites, skill version, and cache reuse.
- Record installation/reload steps and test automatic discovery separately from an explicit `SKILL.md` prompt.
- Run setup, doctor, sample, verify, and render; inspect the contact sheet and export.
- Post a [compatibility report](AGENT_COMPATIBILITY.md) with evidence and limitations. Suggest a README correction only if needed.

Mark speech inspection, transcription, and custom editing untested unless they
were actually performed. A reproducible partial result or failure is useful.

### [#8 - Document a tested Ubuntu standalone setup](https://github.com/aliibtisam1001/reel-editor-skill/issues/8)

Scope: one recorded Ubuntu version and architecture; documentation only.

Acceptance criteria:

- Record actual prerequisite installation commands and verify tool versions in a fresh terminal/session.
- Test the public ZIP outside a repository checkout using new work/output paths.
- Run setup, doctor, sample, verify, and render, noting any browser/system dependencies actually needed.
- Add `docs/LINUX.md` with tested commands and link it from the README prerequisite section.
- Link the evidence in a documentation PR and disclose local/VM/cloud mode, reused software/caches, and untested agent or speech capabilities.

Use the synthetic sample and keep generated media and dependencies out of Git.
Linux regression CI alone does not establish standalone browser-render coverage.

### [#9 - Test standalone paths with spaces and Unicode](https://github.com/aliibtisam1001/reel-editor-skill/issues/9)

Scope: a focused addition to `tests/test_reel.py`, with a minimal portability fix
only if the test exposes a real bug.

Acceptance criteria:

- Build/extract the archive into a temporary skill path containing spaces and Unicode; use a separate workspace with those characters too.
- Run the extracted helper's `sample` command from an unrelated directory, passing subprocess arguments as a list.
- Parse its JSON, verify required assets, and check generated HTML for dependencies on absolute installation/original-repository paths.
- Use filesystem identity checks such as `Path.samefile()` instead of comparing Windows path spellings.
- Pass the existing Windows/Linux Python 3.10/3.12 matrix without adding browser, npm, network, or media-render requirements to this test.

### [#10 - Document editing with a supplied timed transcript](https://github.com/aliibtisam1001/reel-editor-skill/issues/10)

Scope: documentation for agents that cannot inspect speech directly.

Acceptance criteria:

- Add a reference under `.agents/skills/reel-editor/references/` and link it from `SKILL.md` so it ships in the standalone ZIP.
- Include a clearly fictional inline example with phrase start/end times in seconds and an explanation of the timing basis.
- Explain checking phrase order, non-negative timestamps, and bounds against the prepared duration in `prep.json`.
- Show a user prompt supplying the video and transcript while the agent still authors captions and speech-timed motion.
- Explain that the example is input for the agent to read, not an implemented transcript parser or automatic-transcription command.
- Distinguish text timing from vocal emphasis, retain visual review, check links, and build the ZIP to confirm the reference is included.

Keep the example synthetic and inline. The current optional ASR workflow stays
unchanged; do not commit real transcripts, recordings, or generated work.

## Completed starter tasks

| Issue | Delivered contribution | Merged PR |
| --- | --- | --- |
| [#3 - Tested macOS setup](https://github.com/aliibtisam1001/reel-editor-skill/issues/3) | [macOS guide](MACOS.md), with GitHub-hosted CLI-only test evidence and its limits | [#6](https://github.com/aliibtisam1001/reel-editor-skill/pull/6) |
| [#4 - Demo walkthrough](https://github.com/aliibtisam1001/reel-editor-skill/issues/4) | [Bundled silent-sample walkthrough](DEMO_WALKTHROUGH.md) | [#5](https://github.com/aliibtisam1001/reel-editor-skill/pull/5) |
| [#11 - Actionable doctor hints](https://github.com/aliibtisam1001/reel-editor-skill/issues/11) | Additive `next_steps` setup hints in the current source, documentation, and focused regression tests | [#12](https://github.com/aliibtisam1001/reel-editor-skill/pull/12) |

The macOS guide and demo walkthrough were submitted by
[ShashankS1011](https://github.com/ShashankS1011). The doctor enhancement was
submitted by [maxlongartist](https://github.com/maxlongartist). Follow issue links
for the latest status and discussion.
