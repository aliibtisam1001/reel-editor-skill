"""Semantic and static audits for edit plans and hand-authored HyperFrames HTML."""

import hashlib
import html as html_lib
import json
import os
from pathlib import Path
import posixpath
import re
from urllib.parse import unquote

import framing
import html_parse as hp
import plan_model
import transcript as transcript_mod
from transcript import finding, is_number

AUDIT_REPORT = "audit-report.json"
CAPTION_WORD_LIMIT = 4


def _norm_space(text):
    return " ".join((text or "").split())


def _ref_problem(ref, base_dir):
    """Resolve a local asset reference or return (code, message)."""
    if ref is None:
        return ("asset_invalid_path", "Empty reference.")
    raw = ref.strip()
    if not raw:
        return ("asset_invalid_path", "Empty reference.")
    if raw.startswith(("http://", "https://", "//", "data:", "blob:")):
        return ("asset_external_url", f"External or embedded URL reference is not allowed: {raw!r}")
    if re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", raw):
        if raw.lower().startswith("file:"):
            return ("asset_absolute_path", f"Absolute file URL reference is not portable: {raw!r}")
        return ("asset_external_url", f"Non-local URL scheme reference is not allowed: {raw!r}")
    clean = unquote(raw.split("#", 1)[0].split("?", 1)[0])
    if clean.startswith("/") or clean.startswith("\\") or re.match(r"^[A-Za-z]:[\\/]", clean):
        return ("asset_absolute_path", f"Absolute path reference is not portable: {raw!r}")
    if "\\" in clean or "\x00" in clean:
        return ("asset_invalid_path", f"Reference must use forward slashes: {raw!r}")
    parts = clean.split("/")
    if ".." in parts:
        return ("asset_path_traversal", f"Reference escapes the project directory: {raw!r}")
    if any(part in ("", ".") for part in parts):
        return ("asset_invalid_path", f"Reference must be a clean relative path: {raw!r}")
    target = Path(base_dir).joinpath(*parts)
    try:
        resolved = target.resolve()
        base = Path(base_dir).resolve()
    except OSError:
        resolved, base = target, Path(base_dir).resolve()
    if not (resolved == base or base in resolved.parents):
        return ("asset_path_traversal", f"Reference escapes the project directory: {raw!r}")
    if not resolved.is_file():
        return ("asset_missing", f"Referenced file not found: {raw!r}")
    return None


def _doc_findings(hf_app, relative, root, findings):
    """Check local references, forbidden scripts, and basic root metadata."""
    hf_app = Path(hf_app)
    for node in hp.iter_nodes(root):
        if node.tag in ("script", "style", "template"):
            continue
        for attr in ("src",):
            value = node.attrs.get(attr)
            if value is not None:
                problem = _ref_problem(value, hf_app)
                if problem:
                    findings.append(finding(problem[0], problem[1], file=relative, line=node.line,
                                            element=node.tag, attribute=attr))
        if node.tag == "link":
            href = node.attrs.get("href")
            if href is not None:
                problem = _ref_problem(href, hf_app)
                if problem:
                    findings.append(finding(problem[0], problem[1], file=relative, line=node.line,
                                            element=node.tag, attribute="href"))
        if node.tag == "video" and not node.attrs.get("src"):
            findings.append(finding("media_missing_source", "Video element has no local src attribute.",
                                    file=relative, line=node.line))
    for node in hp.iter_nodes(root):
        if node.tag == "style":
            css = hp.node_raw_text(node)
            for match in re.finditer(r"url\(\s*(['\"]?)(.*?)\1\s*\)", css, flags=re.I):
                ref = match.group(2).strip()
                if not ref or ref.startswith("data:"):
                    if ref.startswith("data:"):
                        findings.append(finding("asset_external_url",
                                                "Embedded data: URLs are not portable assets.",
                                                file=relative, line=node.line))
                    continue
                problem = _ref_problem(ref, hf_app)
                if problem:
                    findings.append(finding(problem[0], problem[1], file=relative, line=node.line,
                                            element="style", attribute="url"))
        if node.tag == "script":
            script = hp.node_raw_text(node)
            script_findings = hp.scan_forbidden_js(script, file=relative)
            base_line = node.line
            for item in script_findings:
                item["line"] = base_line + int(item.get("line", 1)) - 1
            findings.extend(script_findings)


def _host_entries(index_root):
    hosts = []
    for node in hp.iter_nodes(index_root):
        src = node.attrs.get("data-composition-src")
        if src is None:
            continue
        start = hp.parse_number(node.attrs.get("data-start"))
        duration = hp.parse_number(node.attrs.get("data-duration"))
        hosts.append({
            "node": node,
            "id": node.attrs.get("id"),
            "composition_id": node.attrs.get("data-composition-id"),
            "src": src,
            "start": start,
            "duration": duration,
            "kind": node.attrs.get("data-track-kind"),
            "line": node.line,
        })
    return hosts


def _extract_captions_from_html(hf_app, index_root, index_name="index.html"):
    """Extract caption beats from a captions composition (or inline captions)."""
    beats = []
    source_file = None
    hosts = _host_entries(index_root)
    candidates = []
    host = next((h for h in hosts if h["kind"] == "captions"), None)
    if host is None:
        host = next((h for h in hosts if "caption" in (h["src"] or "").lower()), None)
    if host is not None:
        candidates.append((host, index_name))
    else:
        # No dedicated captions host: scan composition documents (and index).
        for item in hosts:
            candidates.append((item, index_name))
        candidates.append(({"src": None, "start": 0.0}, index_name))
    for candidate, doc_name in candidates:
        base_start = candidate["start"] if candidate.get("start") is not None else 0.0
        src = candidate.get("src")
        if src:
            relative = posixpath.normpath(posixpath.join(posixpath.dirname(index_name), src))
            path = Path(hf_app) / relative
            if not path.is_file():
                continue
            comp_root = hp.parse_html(path.read_text(encoding="utf-8", errors="replace"))
            doc_source = relative
        else:
            comp_root = index_root
            doc_source = index_name
        caption_nodes = hp.find_all(comp_root, lambda n: n.has_class("caption"))
        for node in caption_nodes:
            text = _norm_space(hp.node_text(node))
            accent = None
            accent_node = hp.find_first(node, lambda n: n.has_class("accent"))
            if accent_node is not None:
                accent = _norm_space(hp.node_text(accent_node))
            clip = node
            while clip is not None and not clip.has_class("clip") and clip.tag not in ("body", "html"):
                clip = clip.parent
            if clip is None or not clip.has_class("clip"):
                clip = node.parent
            start_rel = hp.parse_number(clip.attrs.get("data-start")) if clip and clip.parent is not None else None
            dur = hp.parse_number(clip.attrs.get("data-duration")) if clip and clip.parent is not None else None
            if start_rel is None:
                start_rel = 0.0
            start = base_start + start_rel
            end = start + dur if dur is not None else None
            beat = {"start": start, "end": end, "text": text}
            if accent:
                beat["accent"] = accent
            beats.append(beat)
            source_file = doc_source
    beats.sort(key=lambda b: (b["start"], b["end"] if b["end"] is not None else 0))
    return beats, source_file


def _cues_for_document(script, local_ids, host_duration, relative, findings):
    """Static GSAP cue checks: target existence and cue end bounds."""
    tweens = hp.extract_tweens(script)
    for cue in tweens:
        for target in cue["targets"]:
            if target.startswith("#") and len(target) > 1:
                target_id = target[1:].split(" ", 1)[0].split(":", 1)[0]
                if local_ids is not None and target_id not in local_ids:
                    findings.append(finding("animation_target_missing",
                                            f"Timeline targets {target!r} but no element with that id exists.",
                                            file=relative, time=cue["position"], target=target))
        if host_duration is None:
            continue
        end = cue["position"] + cue["duration"] + cue["delay"]
        if cue["position"] < -1e-6 or end > host_duration + 0.05 + 1e-9:
            findings.append(finding("animation_out_of_bounds",
                                    f"Animation cue {cue['raw_position']!r} (ends {end:.3f}s) runs outside the "
                                    f"{host_duration}s clip.",
                                    file=relative, time=cue["position"]))
    return tweens


def static_audit(hf_app, duration_hint=None):
    """Audit hf_app HTML/CSS/JS files without executing a browser."""
    hf_app = Path(hf_app).resolve()
    findings = []
    index_path = hf_app / "index.html"
    result = {"duration": duration_hint, "hosts": [], "captions": [], "caption_source": None,
              "zooms": [], "html_files": []}
    if not index_path.is_file():
        findings.append(finding("html_index_missing", "hf_app/index.html is missing.", file="index.html"))
        return findings, result
    index_text = index_path.read_text(encoding="utf-8", errors="replace")
    index_root = hp.parse_html(index_text)
    root = hp.find_first(index_root, lambda n: n.tag == "div" and n.attrs.get("id") == "root")
    if root is None:
        findings.append(finding("root_missing", "index.html has no #root element.", file="index.html"))
    else:
        main_duration = hp.parse_number(root.attrs.get("data-duration"))
        if main_duration is None or main_duration <= 0:
            findings.append(finding("duration_invalid", "#root data-duration must be a positive number.",
                                    file="index.html", line=root.line))
        else:
            result["duration"] = main_duration
            if duration_hint is not None and abs(main_duration - float(duration_hint)) > 0.05 + 1e-9:
                findings.append(finding("duration_mismatch",
                                        f"index.html data-duration {main_duration}s does not match prep.json "
                                        f"duration {duration_hint}s.",
                                        file="index.html", line=root.line))
    main_duration = result["duration"]

    _doc_findings(hf_app, "index.html", index_root, findings)
    doc_files = [("index.html", index_root, index_text)]

    hosts = _host_entries(index_root)
    result["hosts"] = [{"id": h["id"], "src": h["src"], "start": h["start"],
                        "duration": h["duration"], "kind": h["kind"]} for h in hosts]
    occupied = []
    for host in hosts:
        node = host["node"]
        rel = host["src"]
        if not rel or _ref_problem(rel, hf_app):
            problem = _ref_problem(rel, hf_app) if rel else ("asset_invalid_path", "Missing data-composition-src.")
            findings.append(finding(problem[0], problem[1], file="index.html", line=host["line"],
                                    element="composition"))
            continue
        relative = posixpath.normpath(posixpath.join(posixpath.dirname("index.html"), rel))
        start, dur = host["start"], host["duration"]
        if start is None or start < -1e-9:
            findings.append(finding("host_time_invalid",
                                    f"Composition host {host['id'] or rel!r} needs a non-negative data-start.",
                                    file="index.html", line=host["line"]))
        if dur is None or dur <= 0:
            findings.append(finding("host_time_invalid",
                                    f"Composition host {host['id'] or rel!r} needs a positive data-duration.",
                                    file="index.html", line=host["line"]))
        elif start is not None:
            if main_duration is not None and start + dur > main_duration + 0.05 + 1e-9:
                findings.append(finding("host_out_of_bounds",
                                        f"Composition host {host['id'] or rel!r} runs past the video duration.",
                                        file="index.html", line=host["line"], time=start))
            track = node.attrs.get("data-track-index")
            for other in occupied:
                if other["track"] != track:
                    continue
                if start < other["end"] - 1e-6 and start + dur > other["start"] + 1e-6:
                    findings.append(finding("host_track_overlap",
                                            f"Composition host {host['id'] or rel!r} overlaps {other['id']!r} "
                                            f"on track {track}.",
                                            file="index.html", line=host["line"], time=start))
            occupied.append({"track": track, "id": host["id"] or rel,
                             "start": start, "end": start + dur})
        path = hf_app / relative
        if not path.is_file():
            # _doc_findings didn't scan this src attribute, so report here.
            findings.append(finding("asset_missing", f"Referenced composition not found: {rel!r}",
                                    file="index.html", line=host["line"]))
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        comp_root = hp.parse_html(text)
        doc_files.append((relative, comp_root, text))
        _doc_findings(hf_app, relative, comp_root, findings)
        ids = {n.attrs.get("id") for n in hp.iter_nodes(comp_root) if n.attrs.get("id")}
        for node in hp.iter_nodes(comp_root):
            tag = node.tag
            if node.has_class("caption") or node.has_class("hook") or node.has_class("section") \
                    or node.has_class("list") or node.has_class("callout") or node.has_class("proof"):
                if not (node.attrs.get("id") or "").strip():
                    findings.append(finding("text_element_missing_id",
                                            f"<{tag} class=\"{node.attrs.get('class', '')}\"> needs an id for "
                                            "reliable animation targeting.",
                                            severity="warning", file=relative, line=node.line))
        for node in hp.iter_nodes(comp_root):
            if node.tag != "script":
                continue
            script = hp.node_raw_text(node)
            _cues_for_document(script, ids, dur, relative, findings)

    # Index timeline: target existence (video-stage allowed) and bounds.
    index_ids = {n.attrs.get("id") for n in hp.iter_nodes(index_root) if n.attrs.get("id")}
    index_tweens = []
    for node in hp.iter_nodes(index_root):
        if node.tag == "script":
            script = hp.node_raw_text(node)
            index_tweens.extend(_cues_for_document(script, index_ids, main_duration, "index.html", findings))
    result["zooms"] = hp.zoom_actions_from_tweens(index_tweens)

    # Captions extracted after all docs are available.
    beats, caption_source = _extract_captions_from_html(hf_app, index_root)
    for beat in beats:
        if beat.get("end") is None:
            findings.append(finding("caption_timing_missing",
                                    f"Caption beat {beat['text']!r} has no data-duration.",
                                    file=caption_source or "index.html", time=beat["start"]))
    result["captions"] = beats
    result["caption_source"] = caption_source
    result["html_files"] = [name for name, _, _ in doc_files]
    return findings, result


def _captions_comparable(captions):
    """True when every caption has the text and times a transcript check needs."""
    return all(isinstance(beat, dict) and isinstance(beat.get("text"), str)
               and is_number(beat.get("start")) and is_number(beat.get("end"))
               for beat in captions)


def _caption_findings(captions, duration, source_file=None, source="plan"):
    """Semantic checks shared by plan captions and extracted HTML beat files."""
    findings = []
    previous = None
    previous_text = ""
    for index, beat in enumerate(captions):
        # validate_plan() already reports malformed plan captions as errors.
        if not isinstance(beat, dict) or not isinstance(beat.get("text") or "", str):
            continue
        where = f"caption beat {index + 1}"
        start, end = beat.get("start"), beat.get("end")
        text = _norm_space(beat.get("text", ""))
        extra = {"source": source, "file": source_file}
        if not text:
            findings.append(finding("caption_text_empty", f"{where} has empty text.", **extra))
            continue
        if not is_number(start):
            findings.append(finding("caption_time_invalid", f"{where} has no valid start time.", **extra))
            continue
        if not is_number(end):
            findings.append(finding("caption_time_invalid", f"{where} has no valid end time.",
                                    time=float(start), **extra))
        else:
            if float(end) <= float(start):
                findings.append(finding("caption_end_before_start",
                                        f"{where} ends at {end}s, not after {start}s.",
                                        time=float(start), **extra))
            if is_number(duration) and (float(start) > float(duration) + 1e-3 or float(end) > float(duration) + 1e-3):
                findings.append(finding("caption_out_of_bounds",
                                        f"{where} ({start}-{end}s) is outside the {duration}s video.",
                                        time=float(end), **extra))
            if previous is not None:
                if float(start) < previous["start"] - 1e-6:
                    findings.append(finding("caption_out_of_order",
                                            f"{where} starts before the previous beat.",
                                            time=float(start), **extra))
                if float(start) < previous["end"] - 1e-6:
                    findings.append(finding("caption_overlap",
                                            f"{where} starts at {start}s before the previous beat ends at {previous['end']}s.",
                                            time=float(start), **extra))
                previous = {"start": float(start), "end": max(float(end), previous["end"])}
            else:
                previous = {"start": float(start), "end": float(end)}
        words = text.split()
        if len(words) > CAPTION_WORD_LIMIT:
            findings.append(finding("caption_word_count",
                                    f"{where} has {len(words)} words; keep caption beats to 1-4 words.",
                                    time=float(start), words=len(words), **extra))
        letters = [ch for ch in text if ch.isalpha()]
        if letters:
            first_alpha = next(ch for ch in text if ch.isalpha())
            previous_closed = (not previous_text.strip()
                               or previous_text.rstrip()[-1:] in ".?!")
            if first_alpha.islower() and previous_closed:
                findings.append(finding("caption_sentence_case",
                                        f"{where} should start with a capital letter (sentence case).",
                                        severity="warning", time=float(start), **extra))
            elif len(words) > 1 and all(ch.isupper() for ch in letters):
                findings.append(finding("caption_sentence_case",
                                        f"{where} is all-caps; captions should use sentence case.",
                                        severity="warning", time=float(start), **extra))
        previous_text = text
        accent = beat.get("accent")
        if accent is not None:
            if not isinstance(accent, str) or not accent.strip() or accent not in text:
                findings.append(finding("caption_accent_not_found",
                                        f"{where} accent {accent!r} is not in the caption text.",
                                        time=float(start), **extra))
            elif len(accent.split()) > CAPTION_WORD_LIMIT:
                findings.append(finding("caption_accent_word_count",
                                        f"{where} accent spans too many words.", **extra))
    return findings


def _css_box_for_node(node, css_index):
    """Approximate a positioned text element box from its CSS and content."""
    props = css_index.props_for(node)
    top = hp.css_px(props.get("top"))
    left = hp.css_px(props.get("left"))
    right = hp.css_px(props.get("right"))
    width = hp.css_px(props.get("width"))
    height = hp.css_px(props.get("height"))
    font_size = hp.css_px(props.get("font-size"))
    if font_size is None and props.get("font"):
        first = re.match(r"^\s*(\d+(?:\.\d+)?)px", props["font"])
        font_size = float(first.group(1)) if first else None
    if font_size is None:
        if node.has_class("hook"):
            font_size = 140.0
        elif node.has_class("caption"):
            font_size = 62.0
        elif node.has_class("section"):
            font_size = 70.0
        elif node.has_class("list"):
            font_size = 52.0
        elif node.has_class("callout"):
            font_size = 44.0
        else:
            font_size = 44.0
    line_height_raw = props.get("line-height")
    line_height = 1.05
    if line_height_raw:
        try:
            line_height = float(line_height_raw)
        except ValueError:
            line_height = 1.05
    if left is None:
        left = 0.0
    if right is not None and width is None:
        width = max(0.0, 1080.0 - left - right)
    if width is None:
        width = max(0.0, 1080.0 - left)
    if top is None:
        top = 0.0
    if height is None:
        text = _norm_space(hp.node_text(node))
        # A list container has line-height on rows; estimate row count from child rows.
        if node.has_class("list") and node.children:
            per_line = max(1, int(width / max(1.0, font_size * 0.54)))
            row_count = sum(
                max(1, -(-len(_norm_space(hp.node_text(child))) // per_line))
                for child in node.children if child.tag in ("div", "p", "li")
            )
            height = max(1, row_count) * font_size * max(1.0, line_height)
        else:
            char_w = max(1.0, font_size * 0.56)
            per_line = max(1, int(width / char_w))
            lines = max(1, int(-(-max(1, len(text)) // per_line)))
            height = lines * font_size * max(1.0, line_height)
    return {"x": left, "y": top, "w": width, "h": height}, props


def _hand_geometry_inputs(hf_app, index_root, caption_source):
    """Build approximate caption/graphic boxes from hand-authored CSS/HTML."""
    hf_app = Path(hf_app)
    css_index = hp.collect_css_index(index_root, str(hf_app))
    docs = [("index.html", index_root)]
    seen = {"index.html"}
    for host in _host_entries(index_root):
        rel = host["src"]
        if not rel:
            continue
        relative = posixpath.normpath(posixpath.join(posixpath.dirname("index.html"), rel))
        if relative in seen:
            continue
        path = hf_app / relative
        if path.is_file():
            seen.add(relative)
            docs.append((relative, hp.parse_html(path.read_text(encoding="utf-8", errors="replace"))))
    captions = []
    graphics = []
    for relative, root in docs:
        css = hp.collect_css_index(root, str(hf_app))
        # Merge document-scoped inline CSS over index CSS.
        merged = hp.CssIndex()
        merged.rules = list(css_index.rules) + list(css.rules)
        if relative == "index.html" or relative == caption_source:
            for node in hp.find_all(root, lambda n: n.has_class("caption")):
                box, _ = _css_box_for_node(node, merged)
                clip = node.parent
                start_rel = hp.parse_number(clip.attrs.get("data-start")) if clip is not None else 0.0
                dur = hp.parse_number(clip.attrs.get("data-duration")) if clip is not None else None
                host_start = 0.0
                for host in _host_entries(index_root):
                    if host["src"] == relative and host["kind"] == "captions":
                        host_start = host["start"] or 0.0
                start = host_start + (start_rel or 0.0)
                captions.append({"box": box, "start": start,
                                 "end": start + dur if dur is not None else None,
                                 "text": _norm_space(hp.node_text(node)),
                                 "chapter": None, "approximate": True})
        for node in hp.iter_nodes(root):
            kind = None
            if node.has_class("hook"):
                kind = "hook"
            elif node.has_class("section"):
                kind = "section"
            elif node.has_class("list"):
                kind = "list"
            elif node.has_class("callout"):
                kind = "callout"
            elif node.has_class("proof"):
                kind = "proof"
            if kind is None:
                continue
            box, props = _css_box_for_node(node, merged)
            if kind in ("list", "callout", "proof") and "top" not in props and "style" not in node.attrs:
                findings_note = True
            clip = node
            while clip is not None and not clip.has_class("clip") and clip.tag not in ("body", "html"):
                clip = clip.parent
            start_rel = hp.parse_number(clip.attrs.get("data-start")) if clip is not None and clip.has_class("clip") else 0.0
            dur = hp.parse_number(clip.attrs.get("data-duration")) if clip is not None and clip.has_class("clip") else None
            host_start = 0.0
            if relative != "index.html":
                for host in _host_entries(index_root):
                    if host["src"] == relative:
                        host_start = host["start"] or 0.0
            start = host_start + (start_rel or 0.0)
            graphics.append({"box": box, "start": start,
                             "end": start + dur if dur is not None else None,
                             "kind": kind, "approximate": True, "chapter": None,
                             "file": relative})
    return captions, graphics


def _boxes_collide(a, b):
    return framing.boxes_intersect(a, b)


def _interval_overlap(a_start, a_end, b_start, b_end):
    if None in (a_start, a_end, b_start, b_end):
        return True
    return a_start < b_end - 1e-6 and a_end > b_start + 1e-6


def _caption_graphic_findings(plan):
    """Advisory card/callout versus caption overlaps for a validated plan.

    Uses estimated plan layout only, so it does not need faces.json and is kept
    out of the face-geometry section.
    """
    graphics = [g for g in plan_model.plan_graphic_boxes(plan) if g["kind"] in ("card", "callout")]
    findings = []
    for index, caption in enumerate(plan["captions"], 1):
        caption_id = f"cap-{index:02d}"
        caption_box = plan_model.caption_box(caption["text"])
        caption_start, caption_end = float(caption["start"]), float(caption["end"])
        for graphic in graphics:
            if not _interval_overlap(caption_start, caption_end, graphic["start"], graphic["end"]):
                continue
            box = graphic["box"]
            if not _boxes_collide(caption_box, box):
                continue
            start = round(max(caption_start, graphic["start"]), 3)
            end = round(min(caption_end, graphic["end"]), 3)
            graphic_id = f"{graphic['chapter']}-{graphic['kind']}"
            findings.append(finding(
                "graphic_overlaps_caption",
                f"Estimated {graphic['kind']} {graphic_id!r} overlaps caption {caption_id!r} "
                f"({caption['text']!r}) from {start:.2f}s to {end:.2f}s; move, resize, or retime the "
                f"{graphic['kind']}, then check the rendered frames.",
                severity="warning", source="layout estimate", file="edit-plan.json",
                time=start, chapter=graphic["chapter"],
                details={"graphic_id": graphic_id, "graphic_kind": graphic["kind"],
                         "graphic_box": box, "caption_id": caption_id,
                         "caption_text": caption["text"], "caption_box": caption_box,
                         "overlap_start": start, "overlap_end": end, "approximate": True},
            ))
    return findings


def _samples_for_interval(samples, start, end):
    """Face state(s) relevant during an overlay interval.

    Sparse face samples describe the subject until the next sample, so include
    the latest sample at or before `start`, every sample inside the interval,
    and fall back to the nearest sample when no others exist.
    """
    if not samples:
        return []
    if start is None:
        start = 0.0
    if None in (start, end):
        return list(samples)
    selected = [(t, f) for t, f in samples if start - 1e-6 <= t <= end + 1e-6]
    before = [(t, f) for t, f in samples if t <= start + 1e-6]
    if before:
        latest = max(t for t, _ in before)
        selected = [(t, f) for t, f in before if abs(t - latest) <= 1e-9] + selected
    if not selected:
        nearest = min(samples, key=lambda item: abs(item[0] - start))
        selected = [nearest]
    return selected


def compute_geometry(work_dir, hf_app, static_result, plan=None, plan_findings=None,
                     hand_captions=None, hand_graphics=None):
    """Geometry findings against faces.json. Always returns the five-key section."""
    work_dir = Path(work_dir)
    geometry = {"checked": False, "source": "none", "errors": 0, "warnings": 0, "findings": []}
    faces_path = work_dir / "faces.json"
    if not faces_path.is_file():
        return geometry
    try:
        faces_doc = framing.load_faces_document(faces_path)
    except ValueError as exc:
        geometry.update({"checked": True, "source": "faces.json"})
        finding_item = finding("faces_invalid", f"faces.json could not be read: {exc}", source="geometry")
        geometry["findings"].append(finding_item)
        return _finalize_geometry(geometry)
    summary = faces_doc.get("summary", {})
    if not summary.get("has_faces"):
        geometry.update({"checked": False, "source": "faces.json"})
        return geometry
    geometry.update({"checked": True, "source": "faces.json"})
    samples = framing.face_samples(faces_doc)
    if not samples:
        return geometry
    safe_zoom_max = float(summary.get("safe_zoom_max", framing.STYLE_MAX_ZOOM))

    # Captions: plan-derived are exact layout estimates (errors); CSS boxes warn.
    if plan is not None:
        caption_ranges = []
        graphics = []
        zooms = []
        # Malformed fields are skipped here; validation reports them as errors.
        if isinstance(plan, dict):
            captions = plan.get("captions")
            for caption in captions if isinstance(captions, list) else []:
                if (isinstance(caption, dict) and isinstance(caption.get("text"), str)
                        and all(is_number(caption.get(k)) for k in ("start", "end"))):
                    caption_ranges.append({"box": plan_model.caption_box(caption["text"]),
                                           "start": float(caption["start"]), "end": float(caption["end"]),
                                           "text": caption["text"], "approximate": False,
                                           "chapter": None})
            graphics = plan_model.plan_graphic_boxes(plan)
            raw_zooms = plan.get("zooms")
            for zoom in raw_zooms if isinstance(raw_zooms, list) else []:
                if not (isinstance(zoom, dict) and is_number(zoom.get("start"))
                        and is_number(zoom.get("scale"))):
                    continue
                if "end" in zoom and zoom.get("end") is not None:
                    if not is_number(zoom.get("end")):
                        continue
                    zend = float(zoom["end"])
                elif is_number(plan.get("duration")):
                    zend = float(plan["duration"])
                else:
                    continue
                zooms.append({"start": float(zoom["start"]), "end": zend, "scale": float(zoom["scale"])})
    else:
        caption_ranges = hand_captions or []
        graphics = hand_graphics or []
        zooms = []
        for action in static_result.get("zooms", []):
            if not is_number(action.get("start")) or not is_number(action.get("scale")):
                continue
            zend = action.get("end")
            if not is_number(zend):
                zend = float(static_result.get("duration") or action["start"])
            zooms.append({"start": float(action["start"]), "end": float(zend),
                          "scale": float(action["scale"])})

    # Caption/head collisions.
    for element in caption_ranges:
        end = element["end"]
        if end is None:
            end = element["start"]
        hits = []
        for time, face in _samples_for_interval(samples, element["start"], end):
            protected = framing.face_protected(face)
            if _boxes_collide(element["box"], protected):
                hits.append((time, protected))
        if hits:
            approximate = bool(element.get("approximate"))
            severity = "warning" if approximate else "error"
            code = "caption_overlaps_head" if not approximate else "caption_overlaps_head_estimate"
            geometry["findings"].append(finding(
                code,
                f"Caption {element.get('text', '')!r} overlaps the protected face box at "
                f"{hits[0][0]:.2f}s ({len(hits)} sampled hit(s)); move it above the head.",
                severity=severity, source="geometry approximation" if approximate else "geometry",
                time=round(element["start"], 3),
                details={"caption_box": element["box"], "face_box": hits[0][1],
                         "caption_start": element["start"], "caption_end": end,
                         "approximate": approximate},
            ))

    # Graphic/head collisions are always warnings (estimates and top graphics).
    for element in graphics:
        end = element.get("end")
        if end is None:
            end = static_result.get("duration")
        hits = []
        for time, face in _samples_for_interval(samples, element.get("start", 0.0), end):
            protected = framing.face_protected(face)
            if _boxes_collide(element["box"], protected):
                hits.append((time, protected))
        if hits:
            geometry["findings"].append(finding(
                "top_graphic_overlaps_head",
                f"Graphic ({element.get('kind')}) overlaps the protected face box at {hits[0][0]:.2f}s "
                f"({len(hits)} sampled hit(s)); keep text off the face.",
                severity="warning", source="geometry approximation",
                time=round(float(element.get("start", 0.0)), 3),
                chapter=element.get("chapter"),
                details={"graphic_kind": element.get("kind"), "graphic_box": element["box"],
                         "face_box": hits[0][1], "approximate": True,
                         "element_start": element.get("start"), "element_end": end},
            ))

    # Zoom exceeds safe limit (errors).
    for zoom in zooms:
        if zoom["scale"] > safe_zoom_max + 1e-9:
            geometry["findings"].append(finding(
                "zoom_exceeds_face_safe_limit",
                f"Zoom scale {zoom['scale']} at {zoom['start']}s exceeds safe_zoom_max {safe_zoom_max}.",
                source="geometry", time=round(zoom["start"], 3),
                details={"scale": zoom["scale"], "safe_zoom_max": safe_zoom_max},
            ))

    # Zoom clips protected core face box (errors).
    origin_x, origin_y = framing.ORIGIN_X, framing.ORIGIN_Y
    for zoom_index, zoom in enumerate(zooms):
        clipped = []
        for time, face in _samples_for_interval(samples, zoom["start"], zoom["end"]):
            core = framing.face_core(face)
            transformed = framing.transform_box(core, zoom["scale"], origin_x, origin_y)
            if not framing.box_inside_canvas(transformed):
                clipped.append((time, core, transformed))
        if clipped:
            geometry["findings"].append(finding(
                "face_clipped_by_zoom",
                f"Protected face box leaves the 1080x1920 frame under the {zoom['scale']}x zoom at "
                f"{zoom['start']}s ({len(clipped)} sampled frame(s)).",
                source="geometry", time=round(zoom["start"], 3),
                details={"scale": zoom["scale"], "zoom_start": zoom["start"],
                         "zoom_end": zoom["end"], "first_time": clipped[0][0],
                         "box": clipped[0][1], "transformed_box": clipped[0][2]},
            ))
    return _finalize_geometry(geometry)


def _finalize_geometry(geometry):
    findings = geometry.get("findings", [])
    findings.sort(key=lambda f: (0 if f["severity"] == "error" else 1, f.get("code", ""),
                                 f.get("time", -1), f.get("message", "")))
    geometry["findings"] = findings
    geometry["errors"] = sum(1 for f in findings if f["severity"] == "error")
    geometry["warnings"] = sum(1 for f in findings if f["severity"] == "warning")
    return geometry


def compact_geometry(geometry, limit=5):
    """Compact geometry summary: same five keys, trimmed findings."""
    return {
        "checked": geometry.get("checked", False),
        "source": geometry.get("source", "none"),
        "errors": geometry.get("errors", 0),
        "warnings": geometry.get("warnings", 0),
        "findings": list(geometry.get("findings", [])[:limit]),
    }


def _dedupe_findings(findings):
    seen = set()
    out = []
    for item in findings:
        signature = (item.get("code"), item.get("severity"), item.get("file"), item.get("line"),
                     item.get("time"), item.get("message"), item.get("chapter"), item.get("source"))
        if signature in seen:
            continue
        seen.add(signature)
        out.append(item)
    return out


def audit_project(work_dir, transcript_path=None):
    """Audit work_dir. Returns (report, report_path). Does not write the report."""
    work_dir = Path(work_dir).expanduser().resolve()
    hf_app = work_dir / "hf_app"
    findings = []
    plan_path = work_dir / plan_model.PLAN_FILE
    prep_path = work_dir / plan_model.PREP_FILE
    prep = None
    if prep_path.is_file():
        try:
            prep = json.loads(prep_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            findings.append(finding("prep_invalid_json", f"prep.json is not valid JSON: {exc}",
                                    file="prep.json"))
    else:
        findings.append(finding("prep_missing", "prep.json was not found; cannot confirm media duration.",
                                severity="warning", file="prep.json"))
    duration_hint = prep.get("duration") if isinstance(prep, dict) else None
    if not is_number(duration_hint):
        duration_hint = None

    static_findings, static_result = static_audit(hf_app, duration_hint=duration_hint)
    findings.extend(static_findings)

    plan = None
    mode = "html"
    plan_findings = []
    if plan_path.is_file():
        mode = "plan"
        try:
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
        except ValueError as exc:
            findings.append(finding("plan_invalid_json", f"edit-plan.json is not valid JSON: {exc}",
                                    file="edit-plan.json"))
        else:
            safe_zoom_max = None
            faces_path = work_dir / "faces.json"
            if faces_path.is_file():
                try:
                    faces_doc = framing.load_faces_document(faces_path)
                    if faces_doc.get("summary", {}).get("has_faces"):
                        safe_zoom_max = faces_doc.get("summary", {}).get("safe_zoom_max")
                except ValueError:
                    pass
            plan_findings = plan_model.validate_plan(
                plan, prep_duration=duration_hint, assets_dir=hf_app / "assets",
                safe_zoom_max=safe_zoom_max,
            )
            findings.extend(plan_findings)
            # Layout estimates assume a well-formed plan; report plan errors first.
            if not any(item["severity"] == "error" for item in plan_findings):
                findings.extend(_caption_graphic_findings(plan))
        # Check compiled HTML freshness against the manifest when present.
        manifest_path = work_dir / ".reel-generated.json"
        if not manifest_path.is_file():
            findings.append(finding("compile_missing",
                                    "edit-plan.json exists but has not been compiled; run compile.",
                                    severity="warning", file="edit-plan.json"))
        else:
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict):
                    raise ValueError("manifest must contain a files object")
            except ValueError as exc:
                findings.append(finding("manifest_invalid",
                                        f".reel-generated.json is invalid: {exc}",
                                        severity="warning", file=".reel-generated.json"))
            else:
                plan_hash = hashlib.sha256(plan_path.read_bytes()).hexdigest()
                if manifest.get("plan_sha256") != plan_hash:
                    findings.append(finding("compile_stale",
                                            "edit-plan.json changed since the last compile; rerun compile.",
                                            severity="warning", file="edit-plan.json"))
                for relative, expected in manifest["files"].items():
                    target = hf_app / relative
                    if not target.is_file():
                        findings.append(finding("compiled_file_missing",
                                                f"Generated file {relative} from the manifest is missing; rerun compile.",
                                                severity="warning", file=relative))
                    elif hashlib.sha256(target.read_bytes()).hexdigest() != expected:
                        findings.append(finding("compiled_file_modified",
                                                f"Generated file {relative} was modified after the last compile; "
                                                "rerun compile or keep the hand edit outside generated files.",
                                                severity="warning", file=relative))

    # Captions semantic checks: prefer plan captions when a plan exists.
    duration = static_result.get("duration") if static_result else duration_hint
    if plan is not None and isinstance(plan, dict) and isinstance(plan.get("captions"), list):
        findings.extend(_caption_findings(plan["captions"], duration, source_file="edit-plan.json", source="plan"))
        # Compare compiled HTML caption beats against plan when both exist.
        if static_result and isinstance(plan.get("captions"), list):
            html_beats = static_result.get("captions") or []
            planned = [b for b in plan["captions"] if isinstance(b, dict)
                       and isinstance(b.get("text"), str) and b["text"]]
            if len(planned) != len(html_beats):
                findings.append(finding(
                    "compiled_captions_mismatch",
                    f"Compiled HTML has {len(html_beats)} caption beat(s) but edit-plan.json has {len(planned)}; "
                    "rerun compile.",
                    severity="warning", file=static_result.get("caption_source") or "index.html",
                ))
            else:
                for index, (pbeat, hbeat) in enumerate(zip(planned, html_beats)):
                    if _norm_space(pbeat.get("text", "")) != _norm_space(hbeat.get("text", "")):
                        findings.append(finding(
                            "compiled_captions_mismatch",
                            f"Compiled caption beat {index + 1} differs from edit-plan.json; rerun compile.",
                            severity="warning", file=static_result.get("caption_source") or "index.html",
                            time=float(hbeat.get("start", 0)),
                        ))
                        break
    elif static_result:
        findings.extend(_caption_findings(static_result.get("captions", []), duration,
                                          source_file=static_result.get("caption_source"), source="html"))

    # Transcript comparison against whichever caption source is authoritative.
    transcript_info = None
    if transcript_path is not None:
        transcript, tfindings = transcript_mod.load_transcript(transcript_path, duration=duration)
        findings.extend(tfindings)
        transcript_info = transcript_mod.transcript_summary(transcript)
        if transcript is not None:
            if plan is not None and isinstance(plan, dict) and isinstance(plan.get("captions"), list):
                if _captions_comparable(plan["captions"]):
                    findings.extend(transcript_mod.compare_captions_to_transcript(
                        plan["captions"], transcript, duration=duration, file="edit-plan.json", source="plan"))
            elif static_result:
                findings.extend(transcript_mod.compare_captions_to_transcript(
                    static_result.get("captions", []), transcript, duration=duration,
                    file=static_result.get("caption_source"), source="html"))

    # Geometry: approximate inputs for hand-authored HTML.
    hand_captions, hand_graphics = [], []
    if plan is None and hf_app.is_dir():
        try:
            index_root = hp.parse_html((hf_app / "index.html").read_text(encoding="utf-8", errors="replace"))
            hand_captions, hand_graphics = _hand_geometry_inputs(
                hf_app, index_root, static_result.get("caption_source") if static_result else None)
        except OSError:
            pass
    geometry = compute_geometry(work_dir, hf_app, static_result or {}, plan=plan,
                                plan_findings=plan_findings, hand_captions=hand_captions,
                                hand_graphics=hand_graphics)
    for item in geometry["findings"]:
        item.setdefault("source", "geometry")
    findings.extend(geometry["findings"])

    findings = _dedupe_findings(findings)
    findings.sort(key=lambda f: (0 if f["severity"] == "error" else 1,
                                 f.get("file", ""), f.get("line", 0),
                                 f.get("time", -1), f.get("code", ""), f.get("message", "")))
    counts = {
        "errors": sum(1 for f in findings if f["severity"] == "error"),
        "warnings": sum(1 for f in findings if f["severity"] == "warning"),
        "findings": len(findings),
    }
    report = {
        "ok": counts["errors"] == 0,
        "mode": mode,
        "work_dir": str(work_dir),
        "hf_app": str(hf_app),
        "duration": round(float(duration), 6) if is_number(duration) else None,
        "plan_path": str(plan_path) if plan_path.is_file() else None,
        "transcript_path": str(Path(transcript_path).expanduser().resolve()) if transcript_path else None,
        "transcript": transcript_info,
        "counts": counts,
        "captions": {
            "count": len(static_result.get("captions", [])) if static_result else 0,
            "source": static_result.get("caption_source") if static_result else None,
        },
        "findings": findings,
        "geometry": geometry,
    }
    return report, work_dir / AUDIT_REPORT


def compact_audit_report(report, report_path):
    return {
        "ok": report["ok"],
        "mode": report["mode"],
        "counts": report["counts"],
        "geometry": compact_geometry(report["geometry"]),
        "report_path": str(report_path),
    }
