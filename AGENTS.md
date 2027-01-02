# Reel Editor

For video editing, read `.agents/skills/reel-editor/SKILL.md` and its two linked
references. That directory is the complete, portable skill; keep it self-contained.

Keep `main` stable. Make changes on a dedicated branch and open a pull request.
Merge through the PR after review and passing checks; do not push changes directly
to `main`. Contributor fixes should stay on their existing PR branch when possible.

Run `python .agents/skills/reel-editor/scripts/reel.py doctor` to check local setup.
Use the helper for preparation, samples, validation, and rendering. Keep user media
and generated work in ignored directories. Never commit personal footage,
transcripts, snapshots, machine-specific paths, or `.hyperframes` history.

When changing the toolkit, run `python -m unittest discover -s tests` and validate
the sample with Hyperframes. Inspect the resulting contact sheets after changes
to HTML, CSS, or animation. Preserve bundled dependency notices and licenses.

Other agents: if automatic skill discovery is unavailable, read the same
`SKILL.md` explicitly. Do not assume the host has audio or image input support;
use a timed transcript and available image tools when needed.
