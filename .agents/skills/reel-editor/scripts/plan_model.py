"""Declarative edit-plan validation, plan init, and shared layout estimates."""

from decimal import Decimal, ROUND_HALF_UP
import json
import math
import os
from pathlib import Path
import re
import tempfile

import framing
import transcript as transcript_mod
from transcript import finding, is_number

PLAN_FILE = "edit-plan.json"
PREP_FILE = "prep.json"
TOL_DURATION = 0.05
TOL_EDGE = 1e-3
POP_DURATION = 0.18
RETURN_DURATION = 0.22
STYLE_MAX_ZOOM = framing.STYLE_MAX_ZOOM
MAX_CAPTION_WORDS = 4
CHAPTER_KINDS = ("hook", "section", "list", "card")
RESERVED_CHAPTER_IDS = frozenset({"captions", "main", "root", "video-stage", "main-video"})
CHAPTER_FIELDS = {
    "hook": {"id", "kind", "start", "duration", "title", "accent", "stickers"},
    "section": {"id", "kind", "start", "duration", "heading", "accent", "heading_at", "stickers", "callout"},
    "list": {"id", "kind", "start", "duration", "heading", "accent", "heading_at", "items", "callout"},
    "card": {"id", "kind", "start", "duration", "heading", "accent", "heading_at", "card", "callout"},
}
SLUG_RE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$")
URL_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
DRIVE_RE = re.compile(r"^[A-Za-z]:[\\/]")

# Plan-derived geometry constants for compiled layouts.
CAPTION_LAYOUT = {
    "left": 100.0,
    "right": 270.0,
    "top": 1130.0,
    "font_size": 52.0,
    "line_height": 1.35,   # 1.5em accent * .9 line-height is the tallest line
    "char_width_ratio": 0.56,
    "width": 1080.0 - 100.0 - 270.0,
}
GRAPHIC_LAYOUT = {
    "hook": {"left": 80.0, "top": 360.0, "right": 80.0, "font_size": 130.0,
             "line_height": 1.0, "char_width_ratio": 0.58},
    "heading": {"left": 60.0, "top": 320.0, "right": 60.0, "font_size": 64.0,
                "line_height": 1.05, "char_width_ratio": 0.54},
    "list": {"left": 170.0, "top": 440.0, "right": 180.0, "font_size": 50.0,
             "line_height": 1.7, "char_width_ratio": 0.54},
    "callout": {"font_size": 44.0, "line_height": 1.1, "char_width_ratio": 0.55,
                "default_width": 360.0},
}


def estimate_lines(text, width, font_size, char_ratio):
    chars_per_line = max(1, int(width / max(1.0, font_size * char_ratio)))
    lines = 0
    for part in str(text).split("\n"):
        lines += max(1, int(math.ceil(len(part) / chars_per_line))) if part else 1
    return max(1, lines)


def caption_box(text):
    lines = estimate_lines(text, CAPTION_LAYOUT["width"], CAPTION_LAYOUT["font_size"],
                           CAPTION_LAYOUT["char_width_ratio"])
    height = lines * CAPTION_LAYOUT["font_size"] * CAPTION_LAYOUT["line_height"]
    return {"x": CAPTION_LAYOUT["left"], "y": CAPTION_LAYOUT["top"],
            "w": CAPTION_LAYOUT["width"], "h": round(height, 3)}


def _text_box(text, left, top, width, layout, allow_break=False):
    body = str(text)
    if not allow_break:
        body = body.replace("\n", " ")
    lines = estimate_lines(body, width, layout["font_size"], layout["char_width_ratio"])
    height = lines * layout["font_size"] * layout["line_height"]
    return {"x": round(float(left), 3), "y": round(float(top), 3),
            "w": round(float(width), 3), "h": round(height, 3)}


def plan_chapter_reveals(chapter):
    """Local reveal times for every animated element in a chapter.

    Invalid cue values are returned as-is (never coerced), so callers can
    check ``is_number`` on every entry and skip the closing-hold calculation
    until validation has reported the real problem.
    """
    def cue(value):
        if value is None:
            return 0.0
        return float(value) if is_number(value) else value

    times = [0.0]
    if chapter.get("kind") != "hook":
        times.append(cue(chapter.get("heading_at", 0.0)))
    for key in ("stickers", "items"):
        entries = chapter.get(key)
        if entries is None:
            continue
        if not isinstance(entries, list):
            times.append(entries)
            continue
        for entry in entries:
            times.append(cue(entry.get("at", 0.0)) if isinstance(entry, dict) else entry)
    for key in ("card", "callout"):
        entry = chapter.get(key)
        if entry:
            times.append(cue(entry.get("at", 0.0)) if isinstance(entry, dict) else entry)
    return times


def plan_closing_hold(plan):
    chapters = plan.get("chapters") or []
    if not chapters:
        return None
    last = chapters[-1]
    if not isinstance(last, dict) or not is_number(last.get("duration")):
        return None
    reveals = plan_chapter_reveals(last)
    if not all(is_number(t) for t in reveals):
        return None
    latest = max(reveals, default=0.0)
    return round(float(last["duration"]) - latest, 6)


def _graphic_number(value, default=None):
    """Coerce a valid finite number for best-effort layout estimates."""
    if value is None:
        return default
    return float(value) if is_number(value) else None


def plan_graphic_boxes(plan):
    """Estimated plan-derived graphic boxes with visible global time ranges.

    Malformed plans may still reach geometry checks (validation reports the
    structural errors). Skip entries without usable numeric geometry instead
    of raising so audit can return its findings.
    """
    boxes = []
    if not isinstance(plan, dict):
        return boxes
    chapters = plan.get("chapters")
    if not isinstance(chapters, list):
        return boxes
    for chapter in chapters:
        if not isinstance(chapter, dict):
            continue
        cid = chapter.get("id")
        # Geometry findings use this reference too; keep invalid IDs out of
        # metadata while validation reports the original malformed value.
        cid = cid if isinstance(cid, str) else None
        cstart = _graphic_number(chapter.get("start", 0.0))
        cdur = _graphic_number(chapter.get("duration", 0.0))
        if cstart is None or cdur is None:
            continue
        cend = cstart + cdur
        kind = chapter.get("kind")
        if kind == "hook":
            layout = GRAPHIC_LAYOUT["hook"]
            width = 1080.0 - layout["left"] - layout["right"]
            box = _text_box(chapter.get("title", ""), layout["left"], layout["top"], width, layout,
                            allow_break=True)
            boxes.append({"chapter": cid, "kind": "hook_title", "box": box,
                          "start": cstart, "end": cend, "approximate": False})
        else:
            heading = chapter.get("heading")
            if heading:
                heading_offset = _graphic_number(chapter.get("heading_at", 0.0))
                if heading_offset is not None:
                    layout = GRAPHIC_LAYOUT["heading"]
                    width = 1080.0 - layout["left"] - layout["right"]
                    hat = cstart + heading_offset
                    boxes.append({"chapter": cid, "kind": "heading",
                                  "box": _text_box(heading, layout["left"], layout["top"], width, layout),
                                  "start": hat, "end": cend, "approximate": False})
        items = chapter.get("items")
        if isinstance(items, list) and items:
            layout = GRAPHIC_LAYOUT["list"]
            width = 1080.0 - layout["left"] - layout["right"]
            y = layout["top"]
            for item in items:
                if not isinstance(item, dict):
                    continue
                at_offset = _graphic_number(item.get("at", 0.0))
                if at_offset is None:
                    continue
                item_box = _text_box(item.get("text", ""), layout["left"], y, width, layout)
                at = cstart + at_offset
                boxes.append({"chapter": cid, "kind": "list_item", "box": item_box,
                              "start": at, "end": cend, "approximate": False})
                y += item_box["h"]
        card = chapter.get("card")
        if isinstance(card, dict):
            at_offset = _graphic_number(card.get("at", 0.0))
            coords = [_graphic_number(card.get(key)) for key in ("left", "top", "width", "height")]
            if at_offset is not None and all(value is not None for value in coords):
                left, top, width, height = coords
                boxes.append({"chapter": cid, "kind": "card",
                              "box": {"x": left, "y": top, "w": width, "h": height},
                              "start": cstart + at_offset, "end": cend, "approximate": False})
        callout = chapter.get("callout")
        if isinstance(callout, dict):
            layout = GRAPHIC_LAYOUT["callout"]
            at_offset = _graphic_number(callout.get("at", 0.0))
            width = _graphic_number(callout.get("width", layout["default_width"]))
            left = _graphic_number(callout.get("left"))
            top = _graphic_number(callout.get("top"))
            if None not in (at_offset, width, left, top):
                boxes.append({"chapter": cid, "kind": "callout",
                              "box": _text_box(callout.get("text", ""), left, top, width, layout),
                              "start": cstart + at_offset, "end": cend, "approximate": False})
    return boxes


def validate_asset_ref(ref, assets_dir=None):
    """Validate a plan asset reference relative to hf_app/assets/.

    Returns (normalized_ref_or_None, (code, message) or None).
    """
    if not isinstance(ref, str) or not ref.strip():
        return None, ("asset_invalid_path", "Asset reference must be a non-empty string.")
    if ref != ref.strip():
        return None, ("asset_invalid_path", f"Asset reference has leading/trailing whitespace: {ref!r}")
    if "\\" in ref or "\x00" in ref:
        return None, ("asset_invalid_path", f"Asset reference must use forward slashes: {ref!r}")
    if URL_RE.match(ref):
        return None, ("asset_external_url", f"Asset reference must not be a URL: {ref!r}")
    if ref.startswith("/") or DRIVE_RE.match(ref):
        return None, ("asset_absolute_path", f"Asset reference must be relative to assets/: {ref!r}")
    parts = ref.split("/")
    if any(part in ("", ".", "..") for part in parts):
        code = "asset_path_traversal" if ".." in parts else "asset_invalid_path"
        return None, (code, f"Asset reference must be a clean relative path without '.' or '..': {ref!r}")
    if assets_dir is not None:
        assets_path = Path(assets_dir).resolve()
        target = assets_path.joinpath(*parts)
        try:
            resolved = target.resolve()
        except OSError:
            resolved = target
        if not (resolved == assets_path or assets_path in resolved.parents):
            return None, ("asset_path_traversal", f"Asset reference escapes assets/: {ref!r}")
        if not resolved.is_file():
            return None, ("asset_missing", f"Referenced asset not found under assets/: {ref}")
    return ref, None


def _add(errors, findings, code, message, **extra):
    item = finding(code, message, **extra)
    findings.append(item)
    if item["severity"] == "error":
        errors.append(item)
    return item


def _check_text(value, where, findings, errors, *, allow_newline=False, field="text"):
    if not isinstance(value, str) or not value.strip():
        _add(errors, findings, "schema_invalid_text", f"{where}.{field} must be a non-empty string.", field=field)
        return False
    if value != value.strip():
        _add(errors, findings, "schema_invalid_text", f"{where}.{field} must not have leading/trailing whitespace.", field=field)
        return False
    if not allow_newline and ("\n" in value or "\r" in value):
        _add(errors, findings, "schema_invalid_text", f"{where}.{field} must be a single line.", field=field)
        return False
    if allow_newline and "\r" in value:
        _add(errors, findings, "schema_invalid_text", f"{where}.{field} must use \\n for line breaks.", field=field)
        return False
    if any(ord(ch) < 32 and ch != "\n" for ch in value):
        _add(errors, findings, "schema_invalid_text", f"{where}.{field} contains control characters.", field=field)
        return False
    return True


def _check_accent(text, accent, where, findings, errors):
    if not isinstance(accent, str) or not accent.strip():
        _add(errors, findings, "accent_invalid", f"{where}.accent must be a non-empty string.")
        return
    if accent not in text:
        _add(errors, findings, "accent_not_found",
             f"{where}.accent {accent!r} is not a substring of the text.")


def _check_number(value, where, key, findings, errors, *, minimum=None, positive=False):
    if not is_number(value):
        _add(errors, findings, "schema_invalid_number", f"{where}.{key} must be a finite number.")
        return False
    if positive and value <= 0:
        _add(errors, findings, "schema_invalid_number", f"{where}.{key} must be positive.")
        return False
    if minimum is not None and value < minimum:
        _add(errors, findings, "schema_invalid_number", f"{where}.{key} must be >= {minimum}.")
        return False
    return True


def _check_cue_time(value, where, key, chapter_duration, findings, errors):
    if not _check_number(value, where, key, findings, errors, minimum=0):
        return False
    if is_number(chapter_duration) and value + POP_DURATION > chapter_duration + TOL_EDGE:
        _add(errors, findings, "chapter_cue_beyond_duration",
             f"{where}.{key} ({value}s) plus the {POP_DURATION}s pop ends after the {chapter_duration}s chapter.",
             time=value)
        return False
    return True


def validate_plan(plan, prep_duration=None, assets_dir=None, safe_zoom_max=None):
    """Validate an edit plan. Returns findings (errors and warnings)."""
    findings = []
    errors = []
    if not isinstance(plan, dict):
        return [finding("plan_invalid", "edit-plan.json must contain a JSON object.")]
    allowed_top = {"version", "duration", "chapters", "captions", "zooms"}
    for key in sorted(set(plan) - allowed_top):
        _add(errors, findings, "schema_unknown_field", f"Unknown plan field: {key}.", field=key)
    for key in ("version", "duration", "chapters", "captions", "zooms"):
        if key not in plan:
            _add(errors, findings, "schema_missing_field", f"Plan is missing required field: {key}.", field=key)
    version = plan.get("version")
    if "version" in plan and (not isinstance(version, int) or isinstance(version, bool) or version != 1):
        _add(errors, findings, "plan_version_unsupported", "Plan version must be 1.")
    duration = plan.get("duration")
    duration_ok = _check_number(duration, "plan", "duration", findings, errors, positive=True)
    if duration_ok and prep_duration is not None:
        if abs(float(duration) - float(prep_duration)) > TOL_DURATION:
            _add(errors, findings, "plan_duration_mismatch",
                 f"Plan duration {duration} does not match prep.json duration {prep_duration} within one frame.",
                 start=float(duration), expected=float(prep_duration))

    chapters = plan.get("chapters")
    chapters_ok = isinstance(chapters, list)
    if "chapters" in plan and not chapters_ok:
        _add(errors, findings, "schema_invalid_type", "Plan chapters must be a list.", field="chapters")
    if chapters_ok and not chapters:
        _add(errors, findings, "chapters_missing", "Plan must define at least one chapter.", field="chapters")
    seen_ids = set()
    timeline = []
    if chapters_ok:
        for index, chapter in enumerate(chapters):
            where = f"chapters[{index}]"
            if not isinstance(chapter, dict):
                _add(errors, findings, "schema_invalid_type", f"{where} must be an object.")
                continue
            cid = chapter.get("id")
            # Findings must stay hashable/sortable for audit dedupe and sort,
            # so a malformed (non-string) id is reported without a chapter ref.
            cid_ref = cid if isinstance(cid, str) else None
            kind = chapter.get("kind")
            if kind not in CHAPTER_KINDS:
                _add(errors, findings, "chapter_kind_invalid",
                     f"{where}.kind must be one of {', '.join(CHAPTER_KINDS)}.", chapter=cid_ref)
                allowed_fields = set(CHAPTER_FIELDS["hook"]) | {"heading", "heading_at", "items", "card", "callout"}
            else:
                allowed_fields = CHAPTER_FIELDS[kind]
            for key in sorted(set(chapter) - allowed_fields):
                _add(errors, findings, "schema_unknown_field",
                     f"{where} has unknown field {key!r} for kind {kind!r}.", chapter=cid_ref, field=key)
            if not isinstance(cid, str) or not SLUG_RE.match(cid) or len(cid) > 48:
                _add(errors, findings, "chapter_id_invalid",
                     f"{where}.id must be a safe lowercase slug (letters, digits, hyphens; max 48).")
            elif cid in RESERVED_CHAPTER_IDS:
                _add(errors, findings, "chapter_id_reserved",
                     f"{where}.id {cid!r} is reserved for the generated player or captions.", chapter=cid_ref)
            elif cid in seen_ids:
                _add(errors, findings, "chapter_duplicate_id", f"Duplicate chapter id: {cid}.", chapter=cid_ref)
            else:
                seen_ids.add(cid)
            start, cdur = chapter.get("start"), chapter.get("duration")
            start_ok = _check_number(start, where, "start", findings, errors, minimum=0)
            dur_ok = _check_number(cdur, where, "duration", findings, errors, positive=True)
            if start_ok and dur_ok:
                timeline.append({"index": index, "id": cid_ref, "start": float(start),
                                 "end": float(start) + float(cdur), "duration": float(cdur)})
            text = None
            if kind == "hook":
                if "title" not in chapter:
                    _add(errors, findings, "chapter_title_missing", f"{where} (hook) requires a title.", chapter=cid_ref)
                elif _check_text(chapter.get("title"), where, findings, errors, allow_newline=True, field="title"):
                    text = chapter["title"]
                    _check_accent(text, chapter["accent"], where, findings, errors) if "accent" in chapter else None
            elif kind in ("section", "list", "card"):
                if "heading" not in chapter:
                    _add(errors, findings, "chapter_heading_missing", f"{where} ({kind}) requires a heading.", chapter=cid_ref)
                elif _check_text(chapter.get("heading"), where, findings, errors, field="heading"):
                    text = chapter["heading"]
                    _check_accent(text, chapter["accent"], where, findings, errors) if "accent" in chapter else None
                if "heading_at" in chapter and dur_ok:
                    _check_cue_time(chapter["heading_at"], where, "heading_at", cdur, findings, errors)
            if kind == "list":
                items = chapter.get("items")
                if not isinstance(items, list) or not items:
                    _add(errors, findings, "list_items_missing", f"{where} (list) requires at least one item.", chapter=cid_ref)
                else:
                    for item_index, item in enumerate(items):
                        iwhere = f"{where}.items[{item_index}]"
                        if not isinstance(item, dict):
                            _add(errors, findings, "schema_invalid_type", f"{iwhere} must be an object.")
                            continue
                        for key in sorted(set(item) - {"text", "highlight", "at"}):
                            _add(errors, findings, "schema_unknown_field",
                                 f"{iwhere} has unknown field {key!r}.", chapter=cid_ref, field=key)
                        if not _check_text(item.get("text"), iwhere, findings, errors):
                            pass
                        elif "highlight" in item:
                            _check_accent(item["text"], item["highlight"], iwhere, findings, errors)
                        if "at" not in item:
                            _add(errors, findings, "schema_missing_field", f"{iwhere}.at is required (local reveal time).",
                                 chapter=cid_ref, field="at")
                        elif dur_ok:
                            _check_cue_time(item["at"], iwhere, "at", cdur, findings, errors)
            if "stickers" in chapter:
                stickers = chapter["stickers"]
                if not isinstance(stickers, list):
                    _add(errors, findings, "schema_invalid_type", f"{where}.stickers must be a list.")
                else:
                    for sticker_index, sticker in enumerate(stickers):
                        swhere = f"{where}.stickers[{sticker_index}]"
                        if not isinstance(sticker, dict):
                            _add(errors, findings, "schema_invalid_type", f"{swhere} must be an object.")
                            continue
                        for key in sorted(set(sticker) - {"src", "left", "top", "width", "height", "at"}):
                            _add(errors, findings, "schema_unknown_field",
                                 f"{swhere} has unknown field {key!r}.", chapter=cid_ref, field=key)
                        ref, problem = validate_asset_ref(sticker.get("src"), assets_dir)
                        if problem:
                            _add(errors, findings, problem[0], f"{swhere}.src: {problem[1]}", chapter=cid_ref)
                        for key in ("left", "top"):
                            if key not in sticker:
                                _add(errors, findings, "schema_missing_field", f"{swhere}.{key} is required.", chapter=cid_ref)
                            else:
                                _check_number(sticker.get(key), swhere, key, findings, errors)
                        for key in ("width", "height"):
                            if key not in sticker:
                                _add(errors, findings, "schema_missing_field", f"{swhere}.{key} is required.", chapter=cid_ref)
                            else:
                                _check_number(sticker.get(key), swhere, key, findings, errors, positive=True)
                        at = sticker.get("at", 0.0)
                        if "at" in sticker and dur_ok:
                            _check_cue_time(at, swhere, "at", cdur, findings, errors)
            if "card" in chapter:
                card = chapter["card"]
                cwhere = f"{where}.card"
                if not isinstance(card, dict):
                    _add(errors, findings, "schema_invalid_type", f"{cwhere} must be an object.")
                else:
                    for key in sorted(set(card) - {"src", "left", "top", "width", "height", "at", "alt"}):
                        _add(errors, findings, "schema_unknown_field",
                             f"{cwhere} has unknown field {key!r}.", chapter=cid_ref, field=key)
                    ref, problem = validate_asset_ref(card.get("src"), assets_dir)
                    if problem:
                        _add(errors, findings, problem[0], f"{cwhere}.src: {problem[1]}", chapter=cid_ref)
                    for key in ("left", "top"):
                        if key not in card:
                            _add(errors, findings, "schema_missing_field", f"{cwhere}.{key} is required.", chapter=cid_ref)
                        else:
                            _check_number(card.get(key), cwhere, key, findings, errors)
                    for key in ("width", "height"):
                        if key not in card:
                            _add(errors, findings, "schema_missing_field", f"{cwhere}.{key} is required.", chapter=cid_ref)
                        else:
                            _check_number(card.get(key), cwhere, key, findings, errors, positive=True)
                    if "at" in card and dur_ok:
                        _check_cue_time(card["at"], cwhere, "at", cdur, findings, errors)
                    if "alt" in card and not isinstance(card["alt"], str):
                        _add(errors, findings, "schema_invalid_type", f"{cwhere}.alt must be a string.", chapter=cid_ref)
            if "callout" in chapter:
                callout = chapter["callout"]
                cwhere = f"{where}.callout"
                if not isinstance(callout, dict):
                    _add(errors, findings, "schema_invalid_type", f"{cwhere} must be an object.")
                else:
                    for key in sorted(set(callout) - {"text", "left", "top", "width", "at", "accent"}):
                        _add(errors, findings, "schema_unknown_field",
                             f"{cwhere} has unknown field {key!r}.", chapter=cid_ref, field=key)
                    if not _check_text(callout.get("text"), cwhere, findings, errors):
                        pass
                    elif "accent" in callout:
                        _check_accent(callout["text"], callout["accent"], cwhere, findings, errors)
                    for key in ("left", "top"):
                        if key not in callout:
                            _add(errors, findings, "schema_missing_field", f"{cwhere}.{key} is required.", chapter=cid_ref)
                        elif _check_number(callout.get(key), cwhere, key, findings, errors, minimum=0) and callout[key] < 0:
                            pass
                    if "width" in callout:
                        _check_number(callout["width"], cwhere, "width", findings, errors, positive=True)
                    if "at" in callout and dur_ok:
                        _check_cue_time(callout["at"], cwhere, "at", cdur, findings, errors)

    if chapters_ok and chapters and timeline:
        expected_start = 0.0
        previous = None
        for entry in timeline:
            if previous is None:
                if abs(entry["start"] - 0.0) > TOL_EDGE:
                    _add(errors, findings, "chapter_timeline_gap",
                         f"First chapter starts at {entry['start']}s instead of 0s.", chapter=entry["id"])
            else:
                if entry["start"] > previous["end"] + TOL_EDGE:
                    _add(errors, findings, "chapter_timeline_gap",
                         f"Gap between chapter {previous['id']} (ends {previous['end']}s) and {entry['id']} (starts {entry['start']}s).",
                         chapter=entry["id"], start=entry["start"])
                elif entry["start"] < previous["end"] - TOL_EDGE:
                    _add(errors, findings, "chapter_timeline_overlap",
                         f"Chapter {entry['id']} starts at {entry['start']}s before chapter {previous['id']} ends at {previous['end']}s.",
                         chapter=entry["id"], start=entry["start"])
            previous = entry
        if duration_ok and abs(previous["end"] - float(duration)) > TOL_EDGE:
            _add(errors, findings, "chapter_timeline_coverage",
                 f"Chapters end at {previous['end']}s but the plan duration is {duration}s.",
                 start=previous["end"], expected=float(duration))
        if duration_ok and len(timeline) == len(chapters):
            last = timeline[-1]
            last_chapter = chapters[last["index"]]
            reveals = plan_chapter_reveals(last_chapter)
            if all(is_number(t) for t in reveals):
                hold = float(last_chapter["duration"]) - max(reveals)
                if float(duration) >= 2.0 - 1e-9:
                    if hold < 2.0 - TOL_EDGE:
                        _add(errors, findings, "closing_hold_too_short",
                             f"Closing chapter holds its final reveal for {hold:.3f}s; keep at least 2.0s.",
                             chapter=last["id"], time=round(hold, 3))
                elif hold < 2.0 - TOL_EDGE:
                    _add(errors, findings, "closing_hold_unavailable",
                         f"Video is shorter than 2s; closing hold is {hold:.3f}s.", severity="warning",
                         chapter=last["id"], time=round(hold, 3))

    captions = plan.get("captions")
    if "captions" in plan and not isinstance(captions, list):
        _add(errors, findings, "schema_invalid_type", "Plan captions must be a list.", field="captions")
    elif isinstance(captions, list):
        if not captions:
            _add(errors, findings, "captions_missing", "Plan has no caption beats.", severity="warning",
                 field="captions")
        previous_caption = None
        previous_caption_text = ""
        for index, caption in enumerate(captions):
            where = f"captions[{index}]"
            if not isinstance(caption, dict):
                _add(errors, findings, "schema_invalid_type", f"{where} must be an object.")
                previous_caption = None
                continue
            for key in sorted(set(caption) - {"start", "end", "text", "accent"}):
                _add(errors, findings, "schema_unknown_field", f"{where} has unknown field {key!r}.", field=key)
            start, end = caption.get("start"), caption.get("end")
            start_ok = _check_number(start, where, "start", findings, errors, minimum=0)
            end_ok = _check_number(end, where, "end", findings, errors, positive=True)
            if start_ok and end_ok:
                if end <= start:
                    _add(errors, findings, "caption_end_before_start",
                         f"{where} ends at {end}s, not after its start {start}s.", time=float(start))
                if duration_ok and (float(start) > float(duration) + TOL_EDGE or float(end) > float(duration) + TOL_EDGE):
                    _add(errors, findings, "caption_out_of_bounds",
                         f"{where} ({start}-{end}s) extends beyond the {duration}s video.", time=float(end))
                if previous_caption is not None:
                    pstart, pend = previous_caption
                    if float(start) < pstart - 1e-6:
                        _add(errors, findings, "caption_out_of_order",
                             f"{where} starts before the previous caption beat.", time=float(start))
                    if float(start) < pend - 1e-6:
                        _add(errors, findings, "caption_overlap",
                             f"{where} starts at {start}s before the previous beat ends at {pend}s.",
                             time=float(start))
                    previous_caption = (float(start), max(float(end), pend))
                else:
                    previous_caption = (float(start), float(end))
            text = caption.get("text")
            if not _check_text(text, where, findings, errors):
                continue
            words = text.split()
            if len(words) > MAX_CAPTION_WORDS:
                _add(errors, findings, "caption_word_count",
                     f"{where} has {len(words)} words ({len(words) > 0 and text!r}); captions allow 1-4 words per beat.",
                     time=float(start) if start_ok else None, words=len(words))
            if len(words) >= 1:
                letters = [ch for ch in text if ch.isalpha()]
                if letters:
                    first_alpha = next((ch for ch in text if ch.isalpha()), "")
                    previous_closed = (not previous_caption_text.strip()
                                       or previous_caption_text.rstrip()[-1:] in ".?!")
                    lower_start = first_alpha.islower() and previous_closed
                    all_caps = len(words) > 1 and all(ch.isupper() for ch in letters)
                    if lower_start or all_caps:
                        _add(errors, findings, "caption_sentence_case",
                             f"{where} should use sentence case.", severity="warning",
                             time=float(start) if start_ok else None)
            previous_caption_text = text
            if "accent" in caption:
                accent = caption["accent"]
                if not isinstance(accent, str) or not accent.strip() or accent.strip() != accent:
                    _add(errors, findings, "caption_accent_invalid",
                         f"{where}.accent must be a non-empty substring without surrounding whitespace.")
                elif accent not in text:
                    _add(errors, findings, "caption_accent_not_found",
                         f"{where}.accent {accent!r} is not a substring of the caption text.")
        if isinstance(captions, list) and not captions:
            pass

    zooms = plan.get("zooms")
    if "zooms" in plan and not isinstance(zooms, list):
        _add(errors, findings, "schema_invalid_type", "Plan zooms must be a list.", field="zooms")
    elif isinstance(zooms, list):
        busy_until = None
        for index, zoom in enumerate(zooms):
            where = f"zooms[{index}]"
            if not isinstance(zoom, dict):
                _add(errors, findings, "schema_invalid_type", f"{where} must be an object.")
                continue
            for key in sorted(set(zoom) - {"start", "end", "scale"}):
                _add(errors, findings, "schema_unknown_field", f"{where} has unknown field {key!r}.", field=key)
            start_ok = _check_number(zoom.get("start"), where, "start", findings, errors, minimum=0)
            # Only a numeric start may ride along as finding time; a malformed
            # value would break audit dedupe/sort instead of being reported.
            zoom_time = float(zoom["start"]) if is_number(zoom.get("start")) else None
            scale = zoom.get("scale")
            scale_ok = _check_number(scale, where, "scale", findings, errors, positive=True)
            end_value = zoom.get("end")
            explicit_end = "end" in zoom and end_value is not None
            end_ok = True if "end" not in zoom else _check_number(end_value, where, "end", findings, errors)

            def add(code, message, **extra):
                item = finding(code, message, **extra)
                findings.append(item)
                if item["severity"] == "error":
                    errors.append(item)

            if start_ok and duration_ok:
                if float(zoom["start"]) >= float(duration) - TOL_EDGE:
                    add("zoom_out_of_bounds", f"{where}.start must be before the video ends ({duration}s).",
                        time=float(zoom["start"]))
                elif float(zoom["start"]) + RETURN_DURATION > float(duration) + TOL_EDGE:
                    add("zoom_out_of_bounds",
                        f"{where}.start needs {RETURN_DURATION}s for its transition and runs past {duration}s.",
                        time=float(zoom["start"]))
            if explicit_end and end_ok and start_ok:
                if float(end_value) <= float(zoom["start"]):
                    add("zoom_end_before_start", f"{where}.end must be after start.", time=float(end_value))
                if duration_ok and float(end_value) > float(duration) + TOL_EDGE:
                    add("zoom_out_of_bounds", f"{where}.end extends beyond the {duration}s video.", time=float(end_value))
                if duration_ok and float(end_value) < float(duration) - TOL_EDGE and float(end_value) + RETURN_DURATION > float(duration) + TOL_EDGE:
                    add("zoom_out_of_bounds",
                        f"{where} return transition from end needs {RETURN_DURATION}s and runs past {duration}s.",
                        time=float(end_value))
            if scale_ok:
                if float(scale) <= 1.0 + 1e-9:
                    add("zoom_scale_invalid", f"{where}.scale must be greater than 1.0.", time=zoom_time)
                if float(scale) > STYLE_MAX_ZOOM + 1e-9:
                    add("zoom_scale_above_style_max",
                        f"{where}.scale {scale} exceeds the {STYLE_MAX_ZOOM} style maximum.",
                        time=zoom_time)
                if safe_zoom_max is not None and float(scale) > float(safe_zoom_max) + 1e-9:
                    add("zoom_exceeds_face_safe_limit",
                        f"{where}.scale {scale} exceeds the face-safe zoom limit {safe_zoom_max}.",
                        time=zoom_time, scale=float(scale), safe_zoom_max=float(safe_zoom_max))
            if start_ok and duration_ok and end_ok:
                effective_end = float(end_value) if explicit_end else float(duration)
                if busy_until is not None and float(zoom["start"]) < busy_until - 1e-6:
                    add("zoom_overlap",
                        f"{where} starts at {zoom['start']}s while the previous zoom (including its {RETURN_DURATION}s transition) "
                        f"is active until {busy_until:.3f}s.", time=float(zoom["start"]))
                if effective_end >= float(duration) - TOL_EDGE:
                    busy_until = float(duration)
                else:
                    busy_until = effective_end + RETURN_DURATION

    findings.sort(key=lambda item: (0 if item["severity"] == "error" else 1, item.get("code", ""),
                                    str(item.get("file", "")), item.get("time", -1), item.get("message", "")))
    return findings


def _read_json(path, label):
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"{label} not found: {path}")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ValueError(f"{label} is not valid JSON: {path}: {exc}") from exc


def _export_time(value, where):
    # Integers are finite even when too large to convert to a float.
    if (not isinstance(value, (int, float)) or isinstance(value, bool)
            or (isinstance(value, float) and not math.isfinite(value)) or value < 0):
        raise ValueError(f"{where} must be a finite non-negative number of seconds.")
    return value


def _srt_millis(seconds, where):
    if seconds >= 360000:
        raise ValueError(f"{where} exceeds the SRT two-digit hour range.")
    millis = int((Decimal(str(seconds)) * 1000).to_integral_value(rounding=ROUND_HALF_UP))
    if millis >= 360000000:
        raise ValueError(f"{where} rounds beyond the SRT two-digit hour range.")
    return millis


def _srt_timestamp(millis):
    seconds, millis = divmod(millis, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{millis:03d}"


def _srt_cues(plan):
    """Validate only the duration and caption data needed by the sidecar."""
    if not isinstance(plan, dict):
        raise ValueError("edit-plan.json must contain an object.")
    duration = _export_time(plan.get("duration"), "Plan duration")
    if duration <= 0:
        raise ValueError("Plan duration must be positive.")
    captions = plan.get("captions")
    if not isinstance(captions, list) or not captions:
        raise ValueError("Plan captions must be a non-empty list of beats.")
    cues = []
    previous_end = 0
    for index, caption in enumerate(captions):
        where = f"captions[{index}]"
        if not isinstance(caption, dict):
            raise ValueError(f"{where} must be an object.")
        text = caption.get("text")
        if (not isinstance(text, str) or not text or text != text.strip()
                or text.splitlines() != [text] or any(ord(ch) < 32 for ch in text)
                or transcript_mod.SRT_RANGE_RE.fullmatch(text)):
            raise ValueError(f"{where}.text must be a non-empty plain-text line without control characters.")
        try:
            text.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise ValueError(f"{where}.text must be valid UTF-8 text.") from exc
        start = _export_time(caption.get("start"), f"{where}.start")
        end = _export_time(caption.get("end"), f"{where}.end")
        if end <= start:
            raise ValueError(f"{where}.end must be after its start.")
        if end > duration:
            raise ValueError(f"{where} ends beyond the plan duration ({duration}s).")
        if start < previous_end:
            raise ValueError(f"{where} overlaps or precedes the previous caption beat.")
        start_ms = _srt_millis(start, f"{where}.start")
        end_ms = _srt_millis(end, f"{where}.end")
        if end_ms <= start_ms:
            raise ValueError(f"{where} collapses after millisecond rounding.")
        cues.append(f"{index + 1}\n{_srt_timestamp(start_ms)} --> {_srt_timestamp(end_ms)}\n{text}\n\n")
        previous_end = end
    return cues


def plan_export_srt(work_dir, output, force=False):
    plan_path = Path(work_dir).expanduser().resolve() / PLAN_FILE
    output = Path(output).expanduser().absolute()
    if output.suffix.lower() != ".srt":
        raise ValueError("Output path must end in .srt.")
    if output.is_symlink():
        raise ValueError(f"Refusing to write a symbolic link: {output}.")
    if output.exists() and not force:
        raise FileExistsError(f"Refusing to overwrite existing subtitle: {output} (use --force).")
    if output.exists() and plan_path.exists() and output.samefile(plan_path):
        raise ValueError(f"Output must not be the input {PLAN_FILE}: {output}.")
    plan = _read_json(plan_path, PLAN_FILE)
    try:
        cues = _srt_cues(plan)
    except ValueError as exc:
        raise ValueError(f"{PLAN_FILE}: {exc}") from exc
    # Encode the entire result before creating a staged file, so invalid Unicode
    # and cue validation cannot affect an existing destination.
    data = "".join(cues).encode("utf-8")
    stage = None
    try:
        with tempfile.NamedTemporaryFile(dir=output.parent, prefix=".reel-srt-", delete=False) as writer:
            stage = Path(writer.name)
            writer.write(data)
        if force:
            os.replace(stage, output)
        else:
            # Unlike a check followed by replace, link atomically refuses a
            # destination created by another writer while staging the data.
            try:
                os.link(stage, output)
            except FileExistsError as exc:
                raise FileExistsError(f"Refusing to overwrite existing subtitle: {output} (use --force).") from exc
    finally:
        if stage is not None:
            stage.unlink(missing_ok=True)
    return {"output_path": str(output), "cue_count": len(cues)}


def plan_init(work_dir, transcript_path=None, force=False):
    work_dir = Path(work_dir).expanduser().resolve()
    prep_path = work_dir / PREP_FILE
    prep = _read_json(prep_path, "prep.json")
    duration = prep.get("duration")
    if not is_number(duration) or duration <= 0:
        raise ValueError("prep.json has no finite positive duration.")
    plan_path = work_dir / PLAN_FILE
    if plan_path.exists() and not force:
        raise FileExistsError(f"Refusing to overwrite existing plan: {plan_path} (use --force).")
    captions = []
    transcript_info = None
    if transcript_path is not None:
        transcript, findings = transcript_mod.load_transcript(transcript_path, duration=duration)
        errors = [item for item in findings if item["severity"] == "error"]
        if errors or transcript is None:
            details = "; ".join(item["message"] for item in errors[:3]) or "unreadable transcript"
            raise ValueError(f"Transcript has validation errors: {details}")
        captions = transcript_mod.build_captions_from_transcript(transcript)
        transcript_info = transcript_mod.transcript_summary(transcript)
    duration_rounded = round(float(duration), 3)
    plan = {
        "version": 1,
        "duration": duration_rounded,
        "chapters": [{
            "id": "ch1",
            "kind": "section",
            "start": 0.0,
            "duration": duration_rounded,
            "heading": "Chapter 1",
        }],
        "captions": captions,
        "zooms": [],
    }
    framing.write_json_atomic(plan_path, plan)
    return {
        "plan_path": str(plan_path),
        "duration": duration_rounded,
        "chapters": 1,
        "captions": len(captions),
        "zooms": 0,
        "transcript": transcript_info,
        "note": ("Caption beats from a phrase-level transcript use estimated inner timings; "
                 "no accents were invented." if transcript_info and transcript_info["kind"] == "phrases"
                 else "Caption beats use exact word-level transcript timings." if transcript_info else
                 "Edit the skeleton chapters, captions, and zooms before compiling."),
    }
