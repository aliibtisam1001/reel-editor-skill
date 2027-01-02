# Optional face-aware framing and geometry checks

Smart framing is optional. The default `prep` crop is exactly the original
cover-and-center 9:16 crop, and the runtime skill remains standard-library
only. Automatic face detection uses optional `opencv-python-headless` (lazy
import) and is never required by `doctor` for `ok: true`, packaging, or the
default test suite.

## Supplying face boxes

`face-boxes` JSON v1 accepts either coordinate space:

```json
{
  "version": 1,
  "coordinate_space": "normalized",
  "samples": [
    {"time": 0.0, "faces": [{"x": 0.35, "y": 0.18, "w": 0.3, "h": 0.3, "confidence": 0.9}]}
  ]
}
```

- `"normalized"`: `x`, `y`, `w`, `h` are fractions (`0..1`) of the analyzed
  image, measured from the top-left.
- `"source_pixels"`: pixels in a `"source": {"width": N, "height": M}` image.
- Samples are ordered by non-decreasing `time` (seconds), and boxes may not
  extend outside the analyzed image.

For `prep --framing auto --face-boxes boxes.json`, boxes are in the raw input
video's coordinate space (normalized fractions or declared pixel dimensions).
`prep` computes one static 9:16 crop that centers horizontally on the primary
subject and keeps the heuristic protected box inside the vertical crop, using
extra headroom above when portrait slack exists. `--framing center` never moves
the crop, even when boxes are given. If `--framing auto` has neither boxes nor
OpenCV, `prep` falls back to the center crop with an explicit warning and
records `framing.used_fallback: true`. With `--cuts`, supplied sample times still
refer to the raw input. `prep` applies the [face sample retiming rules](silence-cuts.md#retime)
before computing the crop. `faces.json` records the prepared duration and sample
times used by `audit` and `verify`.

`reel.py faces <work_dir> --face-boxes boxes.json` writes/updates
`<work_dir>/faces.json` separately from `prep`. For this command, boxes are in
the sampled 1080x1920 normalized-source image space. Without `--face-boxes`,
`faces` runs optional OpenCV detection on `hf_app/assets/source.mp4`; if
OpenCV is not installed it exits with an actionable error.

`--face-fps` (default 1.0 in `faces`, default None/OpenCV default 1.0 in `prep`)
is capped at 10 fps and 300 sampled frames to bound preparation time.

## faces.json

Generated files use 1080x1920 canvas coordinates:

```json
{
  "version": 1,
  "canvas": {"width": 1080, "height": 1920},
  "heuristics": {
    "protected_expansion": {"top": 0.35, "sides": 0.25, "bottom": 0.55},
    "note": "Protected boxes are a documented heuristic ..."
  },
  "samples": [
    {"time": 0.0, "faces": [{
      "x": 360, "y": 350, "w": 340, "h": 380,
      "protected": {"x": 275, "y": 217, "w": 510, "h": 589, "heuristic": true, "clipped": false}
    }]}
  ],
  "summary": {
    "has_faces": true, "safe_zoom_max": 1.08,
    "safe_zoom_unrounded": 1.12,
    "subject_outside_frame_at_rest": false
  },
  "warnings": []
}
```

`x/y/w/h` is the detected face box; `protected` expands it above for the head,
to both sides, and below for chin/neck/microphone clearance (a heuristic, not
ground truth). `safe_zoom_max` is the largest rounded-down scale (clamped to
`1.0..1.08`) that keeps every sampled core face box inside 1080x1920 under
`transform-origin: 50% 52%` (`x=540, y=998.4`). If a face is already outside
the crop at rest, `safe_zoom_max` is `1.0` and
`subject_outside_frame_at_rest` is `true`.

## Geometry audit

Both `audit` and `verify` include a `geometry` object with exactly:

```json
{"checked": true, "source": "faces.json", "errors": 0, "warnings": 1, "findings": []}
```

`checked` is true only when `faces.json` exists, validates, and has faces.
Findings:

- `caption_overlaps_head` (error for plan-derived 1080x1920 caption boxes;
  warning `caption_overlaps_head_estimate` for hand-authored CSS estimates).
- `top_graphic_overlaps_head` (always warning: graphics above the head and
  approximate CSS boxes are estimates).
- `zoom_exceeds_face_safe_limit` and `face_clipped_by_zoom` (errors).

Geometry errors gate `verify` only when `checked` is true. `--compact verify`
keeps the same five keys and trims the findings list; complete findings remain
in `audit-report.json` and `verify-report.json`. `safe_zoom_max` is advisory
for style; all zooms still obey the 1.08 style maximum. `faces.json` is local
working data and is never packaged or committed by the toolkit.
