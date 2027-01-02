# Starter tasks

Pick an [open starter issue](https://github.com/aliibtisam1001/reel-editor-skill/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22)
and comment there to coordinate work. Check the issue's current status before
starting. The open Claude Code (#1) and Cursor (#2) tasks are labeled
`good first issue` and available for volunteers.
The standalone version task (#35) and SRT-export task (#36) are complete in
current `main`, through PRs #37 and #38. The published v1.0.4 ZIP predates
both additions; use a clone or build an archive from current source.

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
| [#35 - Standalone installed-skill version](https://github.com/aliibtisam1001/reel-editor-skill/issues/35) | `--version` reads the installed manifest without external tools; portable CLI regressions cover copied manifests and failure handling | [#37](https://github.com/aliibtisam1001/reel-editor-skill/pull/37) |

## Completed follow-up tasks

| Issue | Delivered contribution | Merged PR |
| --- | --- | --- |
| [#16 - Plans, face framing, and eval design](https://github.com/aliibtisam1001/reel-editor-skill/issues/16) | [Plan/compiler/audit](../.agents/skills/reel-editor/references/edit-plan.md) and [optional face framing](../.agents/skills/reel-editor/references/face-framing.md) shipped in v1.0.4; the [synthetic eval harness](../evals/README.md) remains repository-only; later bugs are separately tracked | [#17](https://github.com/aliibtisam1001/reel-editor-skill/pull/17) |
| [#18 - Plain-text SRT transcript import](https://github.com/aliibtisam1001/reel-editor-skill/issues/18) | SRT input for `plan init` and `audit` in the current source, with a [portable example](../.agents/skills/reel-editor/references/timed-transcript.md#plain-text-srt), timing validation, and regression tests | [#24](https://github.com/aliibtisam1001/reel-editor-skill/pull/24) |
| [#19 - Card/callout overlap warnings](https://github.com/aliibtisam1001/reel-editor-skill/issues/19) | Advisory [layout estimates](../.agents/skills/reel-editor/references/edit-plan.md#cards-and-callouts-over-captions) in the current source, independent of face data; visual review remains required | [#26](https://github.com/aliibtisam1001/reel-editor-skill/pull/26) |
| [#27 - Malformed-caption audit crashes](https://github.com/aliibtisam1001/reel-editor-skill/issues/27) | [Audit guards](../.agents/skills/reel-editor/scripts/audit.py) preserve structured validation findings and CLI report writing for malformed captions, including transcript/face-data cases | [#28](https://github.com/aliibtisam1001/reel-editor-skill/pull/28) |
| [#29 - Malformed-plan audit crashes with face data](https://github.com/aliibtisam1001/reel-editor-skill/issues/29) | Best-effort [geometry handling](../.agents/skills/reel-editor/scripts/audit.py) and [graphic estimates](../.agents/skills/reel-editor/scripts/plan_model.py) skip malformed entries while preserving validation errors, valid-element checks, and CLI report writing | [#30](https://github.com/aliibtisam1001/reel-editor-skill/pull/30) |
| [#33 - Malformed finding-metadata audit crashes](https://github.com/aliibtisam1001/reel-editor-skill/issues/33) | [Typed chapter/time references](../.agents/skills/reel-editor/scripts/plan_model.py) prevent deduplication/sort crashes; [CLI regressions](../tests/test_edit_plan.py) cover malformed IDs and zoom starts, including face data, while retaining validation errors and geometry warnings | [#34](https://github.com/aliibtisam1001/reel-editor-skill/pull/34) |
| [#36 - Portable SRT caption export](https://github.com/aliibtisam1001/reel-editor-skill/issues/36) | [Python-only export](../.agents/skills/reel-editor/references/edit-plan.md#export-a-subtitle-sidecar) preserves caption text with millisecond timestamps, validates inputs, and protects existing output; Unicode, rounding, write-failure, and round-trip regressions | [#38](https://github.com/aliibtisam1001/reel-editor-skill/pull/38) |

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
The standalone version command was contributed by
[SAIKRISHNA1329](https://github.com/SAIKRISHNA1329) in
[PR #37](https://github.com/aliibtisam1001/reel-editor-skill/pull/37).
The SRT caption exporter was contributed by [nandu-p](https://github.com/nandu-p)
in [PR #38](https://github.com/aliibtisam1001/reel-editor-skill/pull/38).
Follow issue links for the latest status and discussion.
