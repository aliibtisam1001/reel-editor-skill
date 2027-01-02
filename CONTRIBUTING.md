# Contributing

Keep the installable skill self-contained in `.agents/skills/reel-editor/`.
Changes must work when that folder is copied into another agent's skill location.
The repository is named `reel-editor-skill`; the installed skill remains named
`reel-editor` so existing prompts and installation paths continue to work.

## Find a first contribution

Start with the [small starter tasks](docs/GOOD_FIRST_ISSUES.md): verify a coding
agent, document macOS setup, or write a reproducible demo walkthrough. Each task
links to its GitHub issue; check its current status and comment there to
coordinate work. For a new task, search existing issues before opening one and
describe the scope you plan to try.

Use the [issue chooser](https://github.com/aliibtisam1001/reel-editor-skill/issues/new/choose)
for a bug report, feature/starter task, or agent compatibility report. For an
agent test, follow the [compatibility checklist](docs/AGENT_COMPATIBILITY.md).
Report failures and untested capabilities as clearly as successes. There is no
requirement to add a feature to contribute a useful compatibility report.

## Branch and pull-request workflow

Keep `main` stable. Create a dedicated branch for each change, push that branch
to your fork (or the repository if you have access), and open a pull request.
Review and passing checks are required before merging. Do not push changes
directly to `main`. Maintainer corrections to a contribution should use its
existing PR branch when possible, preserving the original discussion and credit.

## Development checks

Use Python 3.10+ and Node.js 22.19+. Run `npm ci` for the pinned CLI, then:

```sh
python -m unittest discover -s tests -v
python scripts/package_skill.py
```

The runtime tests use Python's standard library. Audio regression tests use
FFmpeg and FFprobe, and the expected-failure/e2e eval tests also use `espeak-ng`;
those tests are skipped when the tools are unavailable. GitHub Actions tests
Linux and Windows on Python 3.10 and 3.12; both operating systems provide and
verify FFmpeg, FFprobe, and `espeak-ng`. The Windows workflow extracts a pinned,
checksum-verified speech tool and sets its data path. Have FFmpeg,
FFprobe, and `espeak-ng` on PATH locally to run the full regression suite
without skips.

Optional face detection uses a lazy import of `opencv-python-headless`; do not
make OpenCV, network access, paid APIs, or LLM calls requirements for packaging,
`doctor` success, or default tests. New runtime code belongs inside
`.agents/skills/reel-editor/` and must remain portable. The `evals/` harness is
repository-level tooling and must not be added to packaged skill archives.

For declarative edit-plan, framing, and eval changes, keep reports and generated
artifacts (`.reel-generated.json`, `faces.json`, `edit-plan.json`, report JSON,
`evals/.runs/`) out of commits. Run `python evals/run_eval.py --out evals/.runs/check`
when the eval fixture or scorer changes and inspect both reports.

For changes to compositions, CSS, motion, or resource copying, generate a NEW
sample work directory, run the full check, inspect the contact sheets, and render
the result. See README.md for commands. Keep `examples/sample-reel/` synchronized
with `resources/template/`. Demo captions must remain explicitly fictional.

Do not commit recordings, transcripts, generated frames, renders, machine-specific
paths, dependencies, or Hyperframes history. Use ignored `reel_work/` and
`renders/` directories. Retain the root/skill MIT licenses and all third-party
notices. New bundled assets need clear provenance and redistribution terms.

Describe the user-visible behavior and validation in a pull request. For bug
reports, include OS, Python/Node/FFmpeg versions, the command used, and the error.
Use synthetic or public-shareable reproduction material rather than private video.
For documentation-only changes, check links, paths, and commands; video rendering
is only necessary when the change affects that workflow. The pull-request
template asks you to describe the checks you actually performed.
