# Starter tasks

Pick an [open starter issue](https://github.com/aliibtisam1001/reel-editor-skill/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22)
and comment there to coordinate work. Check the issue's current status before
starting. Tasks #7 and #13 are labeled `good first issue` and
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

### [#13 - Verify v1.0.1 automatic skill discovery in other coding agents](https://github.com/aliibtisam1001/reel-editor-skill/issues/13)

Scope: test one actual non-Codex agent version on one operating system using the
[public v1.0.1 ZIP](https://github.com/aliibtisam1001/reel-editor-skill/releases/download/v1.0.1/reel-editor-skill-1.0.1.zip).
Standalone helper checks and relocation into a skill directory do not establish
that an agent discovers or activates the skill automatically.

Acceptance criteria:

- Install in an independent workspace using the host's supported installation/reload steps; link the official instructions used.
- Record the date, agent version/mode, OS, prerequisite versions, directory pattern, and any reused caches or existing browser.
- Test a fresh agent session before explicitly loading `SKILL.md`. Report skill listing, automatic activation, explicit skill invocation, and manual file loading separately.
- Run setup, doctor, sample, verify, and render through the agent; inspect the contact sheet/export and distinguish agent actions from direct terminal checks.
- Post reproducible results using the [compatibility checklist](AGENT_COMPATIBILITY.md), including failures, workarounds, and untested capabilities. Propose a documentation correction if needed.

Coordinate with the existing [Claude Code task (#1)](https://github.com/aliibtisam1001/reel-editor-skill/issues/1),
[Cursor task (#2)](https://github.com/aliibtisam1001/reel-editor-skill/issues/2), and
[Copilot task (#7)](https://github.com/aliibtisam1001/reel-editor-skill/issues/7),
and link existing reports rather than repeating an investigation. This is a
verification gap, not a confirmed discovery bug. One tested agent is a useful
first contribution; leave other agents and spoken editing unverified unless
actually tested.

## Completed starter tasks

| Issue | Delivered contribution | Merged PR |
| --- | --- | --- |
| [#3 - Tested macOS setup](https://github.com/aliibtisam1001/reel-editor-skill/issues/3) | [macOS guide](MACOS.md), with GitHub-hosted CLI-only test evidence and its limits | [#6](https://github.com/aliibtisam1001/reel-editor-skill/pull/6) |
| [#4 - Demo walkthrough](https://github.com/aliibtisam1001/reel-editor-skill/issues/4) | [Bundled silent-sample walkthrough](DEMO_WALKTHROUGH.md) | [#5](https://github.com/aliibtisam1001/reel-editor-skill/pull/5) |
| [#8 - Ubuntu standalone setup](https://github.com/aliibtisam1001/reel-editor-skill/issues/8) | [Ubuntu guide](LINUX.md) with contributor-reported v1.0.4 CLI sample verification/rendering, reused tools/caches, and the untested clean-machine `apt` installation clearly disclosed | [#32](https://github.com/aliibtisam1001/reel-editor-skill/pull/32) |
| [#9 - Standalone paths with spaces and Unicode](https://github.com/aliibtisam1001/reel-editor-skill/issues/9) | [Archive regression test](../tests/test_reel.py) for installed/workspace paths with spaces and Unicode, with passing Windows/Linux Python 3.10/3.12 CI | [#14](https://github.com/aliibtisam1001/reel-editor-skill/pull/14) |
| [#10 - Supplied timed transcript guide](https://github.com/aliibtisam1001/reel-editor-skill/issues/10) | [Guide](../.agents/skills/reel-editor/references/timed-transcript.md) with a fictional transcript, prompt, timing checks, and visual-review guidance, linked from the installed skill | [#15](https://github.com/aliibtisam1001/reel-editor-skill/pull/15) |
| [#11 - Actionable doctor hints](https://github.com/aliibtisam1001/reel-editor-skill/issues/11) | Additive `next_steps` setup hints in the current source, documentation, and focused regression tests | [#12](https://github.com/aliibtisam1001/reel-editor-skill/pull/12) |
| [#20 - Malformed closing-chapter cue validation](https://github.com/aliibtisam1001/reel-editor-skill/issues/20) | [Validation fix](../.agents/skills/reel-editor/scripts/plan_model.py) in the current source, with regression coverage for malformed cue times and valid closing holds | [#23](https://github.com/aliibtisam1001/reel-editor-skill/pull/23) |
| [#21 - Compiler rollback regression](https://github.com/aliibtisam1001/reel-editor-skill/issues/21) | [Failure-injection test](../tests/test_edit_plan.py) verifies restoration of the manifest and original generated files, removal of new files, preservation of user files, and staging cleanup | [#31](https://github.com/aliibtisam1001/reel-editor-skill/pull/31) |
| [#22 - Complete portable edit-plan example](https://github.com/aliibtisam1001/reel-editor-skill/issues/22) | [Example JSON](../.agents/skills/reel-editor/resources/examples/minimal-edit-plan.json) and [fictional 12-second walkthrough](../.agents/skills/reel-editor/references/edit-plan.md#try-a-12-second-edit) in the current source, with compilation, audit, and archive regression coverage | [#25](https://github.com/aliibtisam1001/reel-editor-skill/pull/25) |

## Completed follow-up tasks

| Issue | Delivered contribution | Merged PR |
| --- | --- | --- |
| [#18 - Plain-text SRT transcript import](https://github.com/aliibtisam1001/reel-editor-skill/issues/18) | SRT input for `plan init` and `audit` in the current source, with a [portable example](../.agents/skills/reel-editor/references/timed-transcript.md#plain-text-srt), timing validation, and regression tests | [#24](https://github.com/aliibtisam1001/reel-editor-skill/pull/24) |
| [#19 - Card/callout overlap warnings](https://github.com/aliibtisam1001/reel-editor-skill/issues/19) | Advisory [layout estimates](../.agents/skills/reel-editor/references/edit-plan.md#cards-and-callouts-over-captions) in the current source, independent of face data; visual review remains required | [#26](https://github.com/aliibtisam1001/reel-editor-skill/pull/26) |
| [#27 - Malformed-caption audit crashes](https://github.com/aliibtisam1001/reel-editor-skill/issues/27) | [Audit guards](../.agents/skills/reel-editor/scripts/audit.py) preserve structured validation findings and CLI report writing for malformed captions, including transcript/face-data cases | [#28](https://github.com/aliibtisam1001/reel-editor-skill/pull/28) |
| [#29 - Malformed-plan audit crashes with face data](https://github.com/aliibtisam1001/reel-editor-skill/issues/29) | Best-effort [geometry handling](../.agents/skills/reel-editor/scripts/audit.py) and [graphic estimates](../.agents/skills/reel-editor/scripts/plan_model.py) skip malformed entries while preserving validation errors, valid-element checks, and CLI report writing | [#30](https://github.com/aliibtisam1001/reel-editor-skill/pull/30) |

The macOS guide and demo walkthrough were submitted by
[ShashankS1011](https://github.com/ShashankS1011). The doctor enhancement was
submitted by [maxlongartist](https://github.com/maxlongartist). The spaces/Unicode
regression test and supplied timed transcript guide were submitted by
[sajjalf23](https://github.com/sajjalf23). The closing-cue validation fix was
contributed by [sarthakshetty94](https://github.com/sarthakshetty94) in
[PR #23](https://github.com/aliibtisam1001/reel-editor-skill/pull/23).
Plain-text SRT import was contributed by [magixx259](https://github.com/magixx259)
in [PR #24](https://github.com/aliibtisam1001/reel-editor-skill/pull/24).
The portable edit-plan example and walkthrough were contributed by
[med4ka](https://github.com/med4ka) in
[PR #25](https://github.com/aliibtisam1001/reel-editor-skill/pull/25).
Sajjal also contributed the overlap warnings in
[PR #26](https://github.com/aliibtisam1001/reel-editor-skill/pull/26) and the
caption audit fix in [PR #28](https://github.com/aliibtisam1001/reel-editor-skill/pull/28).
The face-aware audit fix, rollback regression, and Ubuntu guide were contributed
by [Mohamed2Elsherbiny](https://github.com/Mohamed2Elsherbiny) in
[PR #30](https://github.com/aliibtisam1001/reel-editor-skill/pull/30),
[PR #31](https://github.com/aliibtisam1001/reel-editor-skill/pull/31), and
[PR #32](https://github.com/aliibtisam1001/reel-editor-skill/pull/32).
Follow issue links for the latest status and discussion.
