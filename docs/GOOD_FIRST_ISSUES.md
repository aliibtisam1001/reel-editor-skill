# Starter tasks

Pick an [open starter issue](https://github.com/aliibtisam1001/reel-editor-skill/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22)
and comment there to coordinate work. Check the issue's current status before
starting. The open Claude Code (#1) and Cursor (#2) tasks are labeled
`good first issue` and available for volunteers.
The `--version` starter task (#35) is assigned to
[SAIKRISHNA1329](https://github.com/SAIKRISHNA1329). The larger SRT-export task
(#36) is unassigned and labeled `enhancement` and `help wanted`.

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

### [#35 - Add a standalone --version command](https://github.com/aliibtisam1001/reel-editor-skill/issues/35)

Status: **Assigned to [SAIKRISHNA1329](https://github.com/SAIKRISHNA1329)**.
Coordinate with the contributor on the issue before starting related work.

Scope: one small CLI enhancement, stdlib regressions, and concise usage docs.
The proposed `python "<skill_dir>/scripts/reel.py" --version` command should
identify the installed manifest version, without running prerequisite checks.

Acceptance criteria:

- Read the version from the `package.json` next to the installed `SKILL.md`; print one line such as `reel-editor 1.0.4` and exit 0 without a subcommand. List the option in `--help`.
- Work from another directory and from a copied/extracted standalone skill outside the repository. Do not hardcode a version, use the repository-root manifest, run Git, or bump release numbers.
- Launch no external tools, model checks, or network requests; create no project/report files or dependency installations. Normal Python bytecode caches are outside this contract. Preserve existing commands and report fields.
- Return a concise nonzero error for missing, malformed, or invalid manifest version data, without a traceback or invented fallback version.
- Add focused CLI tests using a temporary standalone copy with a changed test-only manifest version. Document usage in the portable skill/reference and README, follow the contributing checks, and disclose any skipped checks.

Start in [reel.py](../.agents/skills/reel-editor/scripts/reel.py), the installed
[package.json](../.agents/skills/reel-editor/package.json), and
[test_reel.py](../tests/test_reel.py). A manifest version does not identify a
Git commit or prove that a clone matches the published ZIP.

## Larger follow-up tasks

### [#36 - Export edit-plan captions as a portable SRT subtitle file](https://github.com/aliibtisam1001/reel-editor-skill/issues/36)

Status: **Available; unassigned**. Labels: `enhancement`, `help wanted`.
Comment on the issue before starting. This enhancement is broader than a first
documentation change and is not labeled `good first issue`.

Scope: add a caption sidecar export from an existing `edit-plan.json`, using
only the installed skill and Python's standard library. The proposed command is:

```sh
python "<skill_dir>/scripts/reel.py" plan export-srt "<work_dir>" "<output.srt>"
```

Acceptance criteria:

- Emit one numbered UTF-8 SRT cue per caption beat, preserving text, case, punctuation, and Unicode without adding HTML/accent/style markup.
- Use deterministic `HH:MM:SS,mmm` timestamps with correct millisecond rounding and second/minute/hour carry; preserve gaps and cue order.
- Reject empty/malformed captions, invalid/non-finite/negative/out-of-bounds times, non-increasing intervals, overlaps/out-of-order cues, and intervals that collapse after rounding. Return actionable errors without tracebacks or silently dropping cues.
- Require an explicit `.srt` output path, refuse an existing target unless `--force` is given, and preserve the target on validation/write failure with staged/atomic writes. Leave the input plan and other project files untouched.
- Return a small JSON success summary with output path and cue count, supporting `--compact` consistently with other plan commands. Keep existing command/report contracts unchanged.
- Require no media, preparation/compile output, Node, FFmpeg, browser, network, or new Python packages. Transcription, caption invention, retiming, rendering, and HTML caption extraction are outside this task.
- Add stdlib tests for Unicode/multiple cues, timestamp boundaries, invalid input, overwrite protection, write failure, and round-tripping through the existing SRT reader within the documented rounding tolerance. Use fictional captions and temporary files.
- Document the example in the portable edit-plan guide, check an independently installed archive, and follow the contributing checks with honest coverage/skip reporting.

Start in [reel.py](../.agents/skills/reel-editor/scripts/reel.py),
[transcript.py](../.agents/skills/reel-editor/scripts/transcript.py),
[plan_model.py](../.agents/skills/reel-editor/scripts/plan_model.py), and
[test_edit_plan.py](../tests/test_edit_plan.py). Keep runtime code and required
references inside `.agents/skills/reel-editor/`. This complements the completed
SRT import in [#18](https://github.com/aliibtisam1001/reel-editor-skill/issues/18).

## Completed starter tasks

| Issue | Delivered contribution | Merged PR / report |
| --- | --- | --- |
| [#3 - Tested macOS setup](https://github.com/aliibtisam1001/reel-editor-skill/issues/3) | [macOS guide](MACOS.md), with GitHub-hosted CLI-only test evidence and its limits | [#6](https://github.com/aliibtisam1001/reel-editor-skill/pull/6) |
| [#4 - Demo walkthrough](https://github.com/aliibtisam1001/reel-editor-skill/issues/4) | [Bundled silent-sample walkthrough](DEMO_WALKTHROUGH.md) | [#5](https://github.com/aliibtisam1001/reel-editor-skill/pull/5) |
| [#7 - Copilot for VS Code investigation](https://github.com/aliibtisam1001/reel-editor-skill/issues/7) | Contributor-reported v1.0.1 discovery and sample workflow on macOS, with an installed-Chrome workaround; spoken editing remained partial due to icon/caption overlap | [Report](https://github.com/aliibtisam1001/reel-editor-skill/issues/7#issuecomment-8120665582) and [follow-up](https://github.com/aliibtisam1001/reel-editor-skill/issues/7#issuecomment-8121058703) |
| [#8 - Ubuntu standalone setup](https://github.com/aliibtisam1001/reel-editor-skill/issues/8) | [Ubuntu guide](LINUX.md) with contributor-reported v1.0.4 CLI sample verification/rendering, reused tools/caches, and the untested clean-machine `apt` installation clearly disclosed | [#32](https://github.com/aliibtisam1001/reel-editor-skill/pull/32) |
| [#9 - Standalone paths with spaces and Unicode](https://github.com/aliibtisam1001/reel-editor-skill/issues/9) | [Archive regression test](../tests/test_reel.py) for installed/workspace paths with spaces and Unicode, with passing Windows/Linux Python 3.10/3.12 CI | [#14](https://github.com/aliibtisam1001/reel-editor-skill/pull/14) |
| [#10 - Supplied timed transcript guide](https://github.com/aliibtisam1001/reel-editor-skill/issues/10) | [Guide](../.agents/skills/reel-editor/references/timed-transcript.md) with a fictional transcript, prompt, timing checks, and visual-review guidance, linked from the installed skill | [#15](https://github.com/aliibtisam1001/reel-editor-skill/pull/15) |
| [#11 - Actionable doctor hints](https://github.com/aliibtisam1001/reel-editor-skill/issues/11) | Additive `next_steps` setup hints in the current source, documentation, and focused regression tests | [#12](https://github.com/aliibtisam1001/reel-editor-skill/pull/12) |
| [#13 - v1.0.1 discovery investigation](https://github.com/aliibtisam1001/reel-editor-skill/issues/13) | Sajjal's Copilot/macOS report separately records automatic listing/activation and explicit loading in independent chats; other agents, environments, and newer releases remain unverified | [Shared evidence in #7](https://github.com/aliibtisam1001/reel-editor-skill/issues/7#issuecomment-8120665582) |
| [#20 - Malformed closing-chapter cue validation](https://github.com/aliibtisam1001/reel-editor-skill/issues/20) | [Validation fix](../.agents/skills/reel-editor/scripts/plan_model.py) in the current source, with regression coverage for malformed cue times and valid closing holds | [#23](https://github.com/aliibtisam1001/reel-editor-skill/pull/23) |
| [#21 - Compiler rollback regression](https://github.com/aliibtisam1001/reel-editor-skill/issues/21) | [Failure-injection test](../tests/test_edit_plan.py) verifies restoration of the manifest and original generated files, removal of new files, preservation of user files, and staging cleanup | [#31](https://github.com/aliibtisam1001/reel-editor-skill/pull/31) |
| [#22 - Complete portable edit-plan example](https://github.com/aliibtisam1001/reel-editor-skill/issues/22) | [Example JSON](../.agents/skills/reel-editor/resources/examples/minimal-edit-plan.json) and [fictional 12-second walkthrough](../.agents/skills/reel-editor/references/edit-plan.md#try-a-12-second-edit) in the current source, with compilation, audit, and archive regression coverage | [#25](https://github.com/aliibtisam1001/reel-editor-skill/pull/25) |

## Completed follow-up tasks

| Issue | Delivered contribution | Merged PR |
| --- | --- | --- |
| [#16 - Plans, face framing, and eval design](https://github.com/aliibtisam1001/reel-editor-skill/issues/16) | [Plan/compiler/audit](../.agents/skills/reel-editor/references/edit-plan.md) and [optional face framing](../.agents/skills/reel-editor/references/face-framing.md) shipped in v1.0.4; the [synthetic eval harness](../evals/README.md) remains repository-only; later bugs are separately tracked | [#17](https://github.com/aliibtisam1001/reel-editor-skill/pull/17) |
| [#18 - Plain-text SRT transcript import](https://github.com/aliibtisam1001/reel-editor-skill/issues/18) | SRT input for `plan init` and `audit` in the current source, with a [portable example](../.agents/skills/reel-editor/references/timed-transcript.md#plain-text-srt), timing validation, and regression tests | [#24](https://github.com/aliibtisam1001/reel-editor-skill/pull/24) |
| [#19 - Card/callout overlap warnings](https://github.com/aliibtisam1001/reel-editor-skill/issues/19) | Advisory [layout estimates](../.agents/skills/reel-editor/references/edit-plan.md#cards-and-callouts-over-captions) in the current source, independent of face data; visual review remains required | [#26](https://github.com/aliibtisam1001/reel-editor-skill/pull/26) |
| [#27 - Malformed-caption audit crashes](https://github.com/aliibtisam1001/reel-editor-skill/issues/27) | [Audit guards](../.agents/skills/reel-editor/scripts/audit.py) preserve structured validation findings and CLI report writing for malformed captions, including transcript/face-data cases | [#28](https://github.com/aliibtisam1001/reel-editor-skill/pull/28) |
| [#29 - Malformed-plan audit crashes with face data](https://github.com/aliibtisam1001/reel-editor-skill/issues/29) | Best-effort [geometry handling](../.agents/skills/reel-editor/scripts/audit.py) and [graphic estimates](../.agents/skills/reel-editor/scripts/plan_model.py) skip malformed entries while preserving validation errors, valid-element checks, and CLI report writing | [#30](https://github.com/aliibtisam1001/reel-editor-skill/pull/30) |
| [#33 - Malformed finding-metadata audit crashes](https://github.com/aliibtisam1001/reel-editor-skill/issues/33) | [Typed chapter/time references](../.agents/skills/reel-editor/scripts/plan_model.py) prevent deduplication/sort crashes; [CLI regressions](../tests/test_edit_plan.py) cover malformed IDs and zoom starts, including face data, while retaining validation errors and geometry warnings | [#34](https://github.com/aliibtisam1001/reel-editor-skill/pull/34) |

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
Her contributor-reported v1.0.1 Copilot/macOS investigation completes #7 and #13
with the documented workaround and partial spoken-edit result. It does not
establish newer release discovery, other agent compatibility, or flawless edits.
The original design in #16 was implemented by
[Mohamed2Elsherbiny](https://github.com/Mohamed2Elsherbiny) in
[PR #17](https://github.com/aliibtisam1001/reel-editor-skill/pull/17).
The face-aware audit fix, rollback regression, and Ubuntu guide were contributed
by [Mohamed2Elsherbiny](https://github.com/Mohamed2Elsherbiny) in
[PR #30](https://github.com/aliibtisam1001/reel-editor-skill/pull/30),
[PR #31](https://github.com/aliibtisam1001/reel-editor-skill/pull/31), and
[PR #32](https://github.com/aliibtisam1001/reel-editor-skill/pull/32).
The malformed finding-metadata fix was contributed by
[Hasnain006-nain](https://github.com/Hasnain006-nain) in
[PR #34](https://github.com/aliibtisam1001/reel-editor-skill/pull/34).
Follow issue links for the latest status and discussion.
