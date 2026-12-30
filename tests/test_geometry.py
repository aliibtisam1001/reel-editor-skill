"""Face-box validation, static crop math, and geometry audit tests."""

import contextlib
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/reel-editor"
SCRIPTS = SKILL / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import audit
import compiler
import framing
import plan_model
import reel


def faces_document_from_samples(samples, duration=12):
    canvas_samples = []
    for sample in samples:
        faces = []
        for face in sample["faces"]:
            faces.append(dict(face))
        canvas_samples.append({"time": sample.get("time", 0.0), "faces": faces})
    return framing.build_faces_document(canvas_samples, duration=duration)


def write_simple_plan(work, chapters=None, captions=None, zooms=None, duration=12):
    plan = {
        "version": 1,
        "duration": duration,
        "chapters": chapters or [
            {"id": "ch1", "kind": "section", "start": 0, "duration": duration,
             "heading": "Chapter 1"}
        ],
        "captions": captions if captions is not None else [
            {"start": 0.2, "end": 3.0, "text": "Make your story", "accent": "story"}
        ],
        "zooms": zooms or [],
    }
    (work / "edit-plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    return plan


def make_work(base, duration=12):
    work = Path(base)
    work.mkdir(parents=True, exist_ok=True)
    hf_app = work / "hf_app"
    reel.stage_template(hf_app, duration=duration, has_audio=True)
    (hf_app / "assets/source.mp4").write_bytes(b"placeholder")
    (work / "prep.json").write_text(json.dumps({
        "duration": duration, "has_audio": True,
        "starter_index_sha256": hashlib.sha256((hf_app / "index.html").read_bytes()).hexdigest(),
    }), encoding="utf-8")
    return work


def write_faces(work, samples, duration=12):
    doc = faces_document_from_samples(samples, duration=duration)
    (work / "faces.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return doc


class FramingMathTests(unittest.TestCase):
    def test_face_box_document_validation_and_coordinate_conversion(self):
        normalized = {
            "version": 1, "coordinate_space": "normalized",
            "samples": [{"time": 0.5, "faces": [
                {"x": 0.4, "y": 0.3, "w": 0.2, "h": 0.25, "confidence": 0.9}
            ]}],
        }
        doc = framing.validate_face_boxes_document(normalized)
        face = doc["samples"][0]["faces"][0]
        self.assertEqual((face["x"], face["y"], face["w"], face["h"]),
                         (0.4, 0.3, 0.2, 0.25))
        self.assertEqual(face["confidence"], 0.9)
        pixels = {
            "version": 1, "coordinate_space": "source_pixels",
            "source": {"width": 1000, "height": 2000},
            "samples": [{"time": 0.5, "faces": [
                {"x": 400, "y": 600, "w": 200, "h": 500}
            ]}],
        }
        pixel_doc = framing.validate_face_boxes_document(pixels)
        pixel_face = pixel_doc["samples"][0]["faces"][0]
        self.assertEqual((pixel_face["x"], pixel_face["y"], pixel_face["w"], pixel_face["h"]),
                         (0.4, 0.3, 0.2, 0.25))
        invalid_cases = [
            {"version": 2, "coordinate_space": "normalized", "samples": []},
            {"version": 1, "coordinate_space": "normalized", "samples": []},
            {"version": 1, "coordinate_space": "pixels", "samples": []},
            {"version": 1, "coordinate_space": "normalized", "extra": 1,
             "samples": [{"time": 0.0, "faces": []}]},
            {"version": 1, "coordinate_space": "normalized",
             "samples": [{"time": 0.5, "faces": []}, {"time": 0.4, "faces": []}]},
            {"version": 1, "coordinate_space": "normalized",
             "samples": [{"time": 0.0, "faces": [{"x": 0.9, "y": 0.0, "w": 0.2, "h": 0.1}]}]},
            {"version": 1, "coordinate_space": "source_pixels",
             "samples": [{"time": 0.0, "faces": []}]},
        ]
        for case in invalid_cases:
            with self.assertRaises(ValueError):
                framing.validate_face_boxes_document(case, duration=12)
        with self.assertRaises(ValueError):
            framing.validate_face_boxes_document(
                {"version": 1, "coordinate_space": "normalized",
                 "samples": [{"time": 13, "faces": []}]}, duration=12)

    def test_protected_box_heuristic_zoom_limit_and_origin(self):
        face = {"x": 400.0, "y": 500.0, "w": 200.0, "h": 200.0}
        protected = framing.expand_protected(face)
        self.assertEqual(protected["x"], 350.0)
        self.assertEqual(protected["y"], 430.0)
        self.assertEqual(protected["w"], 300.0)
        self.assertEqual(protected["h"], 380.0)
        self.assertTrue(protected["heuristic"])
        self.assertFalse(protected["clipped"])
        edge = framing.expand_protected({"x": 0.0, "y": 0.0, "w": 100.0, "h": 100.0})
        self.assertEqual((edge["x"], edge["y"]), (0.0, 0.0))
        self.assertTrue(edge["clipped"])
        limit = framing.safe_zoom_limit([{"x": 20.0, "y": 100.0, "w": 100.0, "h": 100.0}])
        self.assertLess(limit["safe_zoom_max"], 1.08)
        self.assertEqual(limit["safe_zoom_max"], 1.03)
        self.assertFalse(limit["subject_outside_frame_at_rest"])
        centered = framing.safe_zoom_limit([face])
        self.assertEqual(centered["safe_zoom_max"], 1.08)
        outside = framing.safe_zoom_limit([{"x": -50.0, "y": 500.0, "w": 100.0, "h": 100.0}])
        self.assertEqual(outside["safe_zoom_max"], 1.0)
        self.assertTrue(outside["subject_outside_frame_at_rest"])
        self.assertEqual((framing.ORIGIN_X, framing.ORIGIN_Y), (540.0, 998.4))

    def test_auto_crop_centers_on_subject_and_protects_it(self):
        source = {"width": 1920, "height": 1080}
        # Face near the right: center crop would be near x=656, subject crop shifts right.
        samples = [{"time": 0.0, "faces": [
            {"x": 1400.0, "y": 180.0, "w": 240.0, "h": 280.0}
        ]}]
        result = framing.compute_auto_crop(1920, 1080, samples)
        crop = result["crop"]
        self.assertFalse(result["used_fallback"])
        self.assertGreater(crop["x"], 1000)
        self.assertTrue(crop["x"] % 2 == 0 and crop["w"] % 2 == 0)
        env = result["envelope"]
        self.assertLessEqual(crop["x"], env["x"])
        self.assertGreaterEqual(crop["x"] + crop["w"], env["x"] + env["w"])
        self.assertLessEqual(crop["y"], env["y"])
        self.assertGreaterEqual(crop["y"] + crop["h"], env["y"] + env["h"])
        fallback = framing.compute_auto_crop(1920, 1080, [{"time": 0.0, "faces": []}])
        self.assertTrue(fallback["used_fallback"])
        self.assertEqual(fallback["crop"], framing._even_window(656.25, 0, 607.5, 1080, 1920, 1080))
        # Portrait source with vertical slack keeps headroom above the protected box.
        portrait = framing.compute_auto_crop(1080, 2400, [{"time": 0.0, "faces": [
            {"x": 350.0, "y": 1100.0, "w": 300.0, "h": 360.0}
        ]}])
        self.assertFalse(portrait["used_fallback"])
        self.assertTrue(portrait["crop"]["x"] <= portrait["envelope"]["x"])
        self.assertTrue(portrait["crop"]["y"] + portrait["crop"]["h"] >=
                        portrait["envelope"]["y"] + portrait["envelope"]["h"])

    def test_source_to_canvas_and_detection_sampling_caps(self):
        source = [{"time": 1.0, "faces": [{"x": 100, "y": 200, "w": 100, "h": 100}]}]
        crop = {"x": 50, "y": 100, "w": 400, "h": 800}
        mapped = framing.source_to_canvas(source, 500, 1000, crop)
        face = mapped[0]["faces"][0]
        self.assertEqual(face, {"x": 135.0, "y": 240.0, "w": 270.0, "h": 240.0})
        times, effective, warnings = framing.detection_times(100, 10)
        self.assertEqual(len(times), 300)
        self.assertLess(effective, 10)
        self.assertTrue(warnings)
        self.assertEqual(times[0], 0.0)
        self.assertLess(times[-1], 100)
        for bad in (0, -1, 11, float("inf"), "1"):
            with self.assertRaises((ValueError, TypeError)):
                framing.detection_times(10, bad)

    def test_faces_document_shape_separates_core_and_protected(self):
        doc = faces_document_from_samples([{"time": 0.0, "faces": [
            {"x": 360.0, "y": 300.0, "w": 200.0, "h": 200.0}
        ]}])
        face = doc["samples"][0]["faces"][0]
        self.assertEqual(face["x"], 360.0)
        self.assertEqual(face["protected"]["x"], 310.0)
        self.assertTrue(face["protected"]["heuristic"])
        self.assertTrue(doc["summary"]["has_faces"])
        self.assertEqual(doc["canvas"], {"width": 1080, "height": 1920})
        self.assertIn("protected_expansion", doc["heuristics"])
        self.assertTrue(doc["heuristics"]["note"])
        empty = faces_document_from_samples([])
        self.assertFalse(empty["summary"]["has_faces"])
        self.assertEqual(empty["summary"]["safe_zoom_max"], 1.08)


class GeometryAuditTests(unittest.TestCase):
    def test_no_faces_geometry_is_unchecked_five_keys(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            write_simple_plan(work)
            compiler.compile_project(work)
            report, _ = audit.audit_project(work)
            self.assertEqual(set(report["geometry"]),
                             {"checked", "source", "errors", "warnings", "findings"})
            self.assertFalse(report["geometry"]["checked"])
            empty_doc = faces_document_from_samples([{"time": 0.0, "faces": []}])
            (work / "faces.json").write_text(json.dumps(empty_doc), encoding="utf-8")
            report, _ = audit.audit_project(work)
            self.assertFalse(report["geometry"]["checked"])
            self.assertEqual(report["geometry"]["source"], "faces.json")

    def test_plan_caption_collision_is_error_and_graphics_are_warnings(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            write_simple_plan(work)
            compiler.compile_project(work)
            write_faces(work, [{"time": 0.0, "faces": [
                {"x": 400.0, "y": 700.0, "w": 280.0, "h": 300.0}
            ]}])
            report, _ = audit.audit_project(work)
            geometry = report["geometry"]
            self.assertTrue(geometry["checked"])
            codes = [f["code"] for f in geometry["findings"]]
            self.assertIn("caption_overlaps_head", codes)
            self.assertEqual(geometry["errors"], 1)
            self.assertFalse(report["ok"])
            caption_finding = next(f for f in geometry["findings"]
                                   if f["code"] == "caption_overlaps_head")
            self.assertEqual(caption_finding["severity"], "error")
            self.assertEqual(caption_finding["details"]["face_box"]["y"], 595.0)

    def test_plan_top_graphic_overlap_is_warning_only(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            write_simple_plan(
                work,
                chapters=[{"id": "ch1", "kind": "hook", "start": 0, "duration": 12,
                           "title": "Big hook title"}],
                captions=[{"start": 0.2, "end": 3.0, "text": "Safe caption"}],
            )
            compiler.compile_project(work)
            write_faces(work, [{"time": 0.0, "faces": [
                {"x": 400.0, "y": 350.0, "w": 280.0, "h": 300.0}
            ]}])
            report, _ = audit.audit_project(work)
            geometry = report["geometry"]
            self.assertTrue(geometry["checked"])
            codes = [f["code"] for f in geometry["findings"]]
            self.assertIn("top_graphic_overlaps_head", codes)
            self.assertNotIn("caption_overlaps_head", codes)
            self.assertEqual(geometry["errors"], 0)
            self.assertGreaterEqual(geometry["warnings"], 1)
            self.assertTrue(report["ok"])
            finding_item = next(f for f in geometry["findings"]
                                if f["code"] == "top_graphic_overlaps_head")
            self.assertEqual(finding_item["severity"], "warning")

    def test_zoom_safe_limit_and_clipping_are_errors(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            write_simple_plan(work, zooms=[{"start": 1.0, "end": 5.0, "scale": 1.05}],
                              captions=[{"start": 0.2, "end": 0.8, "text": "Safe caption"}])
            compiler.compile_project(work)
            doc = write_faces(work, [{"time": 0.0, "faces": [
                {"x": 20.0, "y": 100.0, "w": 100.0, "h": 100.0}
            ]}])
            self.assertEqual(doc["summary"]["safe_zoom_max"], 1.03)
            report, _ = audit.audit_project(work)
            geometry = report["geometry"]
            codes = [f["code"] for f in geometry["findings"]]
            self.assertIn("zoom_exceeds_face_safe_limit", codes)
            self.assertIn("face_clipped_by_zoom", codes)
            self.assertGreaterEqual(geometry["errors"], 2)
            self.assertFalse(report["ok"])

    def test_malformed_plan_fields_do_not_crash_geometry_audit(self):
        cases = [
            ("string zoom", {"zooms": ["zoom"]}, "zooms[0]", "schema_invalid_type"),
            ("non-list zooms", {"zooms": "zoom"}, "Plan zooms must be a list", "schema_invalid_type"),
            ("non-list chapters", {"chapters": "chapters"}, "Plan chapters must be a list",
             "schema_invalid_type"),
            ("non-object chapter", {"chapters": ["chapters"]}, "chapters[0]", "schema_invalid_type"),
            ("malformed callout", {"chapters": [
                {"id": "ch1", "kind": "section", "start": 0, "duration": 12, "heading": "Demo",
                 "callout": {"text": "note", "left": "x", "top": 700}}
            ]}, "chapters[0].callout.left", "schema_invalid_number"),
            ("malformed heading cue", {"chapters": [
                {"id": "ch1", "kind": "section", "start": 0, "duration": 12, "heading": "Demo",
                 "heading_at": "soon"}
            ]}, "chapters[0].heading_at", "schema_invalid_number"),
            ("malformed card", {"chapters": [
                {"id": "ch1", "kind": "card", "start": 0, "duration": 12, "heading": "Demo",
                 "card": {"src": "sticker-star.svg", "left": "x", "top": 1000,
                          "width": 500, "height": 400}}
            ]}, "chapters[0].card.left", "schema_invalid_number"),
        ]
        for label, overrides, location, code in cases:
            with self.subTest(label), tempfile.TemporaryDirectory() as temp:
                work = make_work(Path(temp) / "work")
                plan = {
                    "version": 1,
                    "duration": 12,
                    "chapters": [{"id": "ch1", "kind": "section", "start": 0,
                                  "duration": 12, "heading": "Chapter 1"}],
                    "captions": [{"start": 0.2, "end": 3.0, "text": "Make your story"}],
                    "zooms": [],
                }
                plan.update(overrides)
                (work / "edit-plan.json").write_text(json.dumps(plan), encoding="utf-8")
                write_faces(work, [{"time": 0.0, "faces": [
                    {"x": 20.0, "y": 100.0, "w": 100.0, "h": 100.0}
                ]}])
                report, _ = audit.audit_project(work)
                self.assertFalse(report["ok"])
                self.assertEqual(set(report["geometry"]),
                                 {"checked", "source", "errors", "warnings", "findings"})
                self.assertTrue(report["geometry"]["checked"])
                self.assertEqual(report["geometry"]["source"], "faces.json")
                self.assertEqual(report["geometry"]["findings"], [])
                matching = [f for f in report["findings"] if f["code"] == code
                            and location in f["message"]]
                self.assertTrue(matching, report["findings"])

        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            (work / "edit-plan.json").write_text("[]", encoding="utf-8")
            write_faces(work, [{"time": 0.0, "faces": [
                {"x": 20.0, "y": 100.0, "w": 100.0, "h": 100.0}
            ]}])
            report, _ = audit.audit_project(work)
            self.assertFalse(report["ok"])
            self.assertIn("plan_invalid", {f["code"] for f in report["findings"]})
            self.assertEqual(set(report["geometry"]),
                             {"checked", "source", "errors", "warnings", "findings"})

    def test_cli_audit_writes_report_for_malformed_plan_with_faces(self):
        cases = [
            ("string zoom", {"zooms": ["zoom"]}, "zooms[0]"),
            ("malformed callout", {"chapters": [
                {"id": "ch1", "kind": "section", "start": 0, "duration": 12, "heading": "Demo",
                 "callout": {"text": "note", "left": "x", "top": 700}}
            ]}, "chapters[0].callout.left"),
        ]
        for label, overrides, location in cases:
            with self.subTest(label), tempfile.TemporaryDirectory() as temp:
                work = make_work(Path(temp) / "work")
                plan = {
                    "version": 1,
                    "duration": 12,
                    "chapters": [{"id": "ch1", "kind": "section", "start": 0,
                                  "duration": 12, "heading": "Chapter 1"}],
                    "captions": [{"start": 0.2, "end": 3.0, "text": "Make your story"}],
                    "zooms": [],
                }
                plan.update(overrides)
                (work / "edit-plan.json").write_text(json.dumps(plan), encoding="utf-8")
                write_faces(work, [{"time": 0.0, "faces": [
                    {"x": 20.0, "y": 100.0, "w": 100.0, "h": 100.0}
                ]}])
                result = subprocess.run(
                    [sys.executable, str(SCRIPTS / "reel.py"), "audit", str(work), "--compact"],
                    capture_output=True, text=True)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                printed = json.loads(result.stdout)
                self.assertFalse(printed["ok"])
                self.assertEqual(set(printed["geometry"]),
                                 {"checked", "source", "errors", "warnings", "findings"})
                report_path = work / "audit-report.json"
                self.assertTrue(report_path.is_file())
                full = json.loads(report_path.read_text(encoding="utf-8"))
                self.assertTrue(any(location in finding["message"] for finding in full["findings"]))

    def test_plan_graphic_boxes_skip_malformed_entries(self):
        valid = {"id": "ok", "kind": "section", "start": 0, "duration": 4, "heading": "Keep me"}
        boxes = plan_model.plan_graphic_boxes({
            "chapters": [
                valid,
                "not-a-chapter",
                {"id": "bad-time", "kind": "section", "start": "zero", "duration": 4,
                 "heading": "Skip"},
                {"id": "bad-card", "kind": "card", "start": 0, "duration": 4, "heading": "Skip",
                 "card": {"left": "x", "top": 100, "width": 200, "height": 100}},
                {"id": "bad-callout", "kind": "section", "start": 0, "duration": 4,
                 "heading": "Skip", "callout": {"text": "Skip", "left": "x", "top": 500}},
            ],
        })
        self.assertEqual([(box["chapter"], box["kind"]) for box in boxes],
                         [("ok", "heading"), ("bad-card", "heading"), ("bad-callout", "heading")])
        self.assertEqual(plan_model.plan_graphic_boxes([]), [])
        self.assertEqual(plan_model.plan_graphic_boxes({"chapters": "bad"}), [])

    def test_hand_authored_css_geometry_is_warning_estimate(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            hf_app = work / "hf_app"
            (hf_app / "assets").mkdir(parents=True)
            (hf_app / "assets/source.mp4").write_bytes(b"x")
            (work / "prep.json").write_text(json.dumps({"duration": 12}), encoding="utf-8")
            (hf_app / "index.html").write_text("""<!doctype html><html><head>
            <style>.caption{top:1130px;left:100px;right:270px;font-size:52px}
            .hook{top:360px;left:80px;right:80px;font-size:130px}</style></head><body>
            <div id="root" data-composition-id="main" data-duration="12">
            <div id="video-stage"><video id="v" src="assets/source.mp4"></video></div>
            <div id="cap" class="clip" data-start="0" data-duration="12">
              <div class="caption">This caption sits low</div></div>
            <h1 id="hook-title" class="clip hook">Top hook</h1>
            </div></body></html>""", encoding="utf-8")
            write_faces(work, [{"time": 0.0, "faces": [
                {"x": 400.0, "y": 500.0, "w": 280.0, "h": 420.0}
            ]}])
            report, _ = audit.audit_project(str(work))
            geometry = report["geometry"]
            codes = [f["code"] for f in geometry["findings"]]
            self.assertIn("caption_overlaps_head_estimate", codes)
            self.assertIn("top_graphic_overlaps_head", codes)
            self.assertEqual(geometry["errors"], 0)
            self.assertGreaterEqual(geometry["warnings"], 2)
            self.assertTrue(report["ok"])

    def test_verify_gates_on_checked_geometry_error_and_compacts_findings(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            hf_app = work / "hf_app"
            (hf_app / "index.html").write_text("""<!doctype html><html><body>
            <div id="root" data-composition-id="main" data-duration="12">
            <div id="video-stage"><video id="v" src="assets/source.mp4"></video></div>
            </div><script>const tl=gsap.timeline({paused:true});
            tl.to('#video-stage',{scale:1.05,duration:.22},1);
            window.__timelines={};window.__timelines.main=tl;</script></body></html>""",
                                               encoding="utf-8")
            write_faces(work, [{"time": 0.0, "faces": [
                {"x": 0.0, "y": 100.0, "w": 100.0, "h": 100.0}
            ]}])
            report = {
                "ok": True, "browserSkipped": False,
                "lint": {"errorCount": 0}, "runtime": {"errorCount": 0},
                "layout": {"errorCount": 0, "findings": []},
                "contrast": {"checked": 1, "passed": 1, "warningCount": 0},
                "craft": {"findings": []},
            }
            processes = [
                SimpleNamespace(returncode=0, stdout=json.dumps(report), stderr=""),
                SimpleNamespace(returncode=0, stdout="snapshot ok", stderr=""),
            ]
            out = io.StringIO()
            with patch.object(reel, "hf_command", side_effect=lambda args, cwd: args), \
                    patch.object(reel, "run_cmd", side_effect=processes), \
                    contextlib.redirect_stdout(out), self.assertRaises(SystemExit) as failure:
                reel.cmd_verify(str(work), "1.0", compact=True)
            self.assertEqual(failure.exception.code, 1)
            printed = json.loads(out.getvalue())
            self.assertFalse(printed["ok"])
            self.assertEqual(set(printed["geometry"]),
                             {"checked", "source", "errors", "warnings", "findings"})
            self.assertTrue(printed["geometry"]["checked"])
            self.assertGreaterEqual(printed["geometry"]["errors"], 1)
            self.assertLessEqual(len(printed["geometry"]["findings"]), 5)
            full = json.loads((work / "verify-report.json").read_text())
            self.assertTrue(full["geometry"]["checked"])
            self.assertGreaterEqual(len(full["geometry"]["findings"]),
                                    len(printed["geometry"]["findings"]))
            self.assertTrue((work / "verify-report.json").is_file())


class CaptionGraphicOverlapTests(unittest.TestCase):
    CODE = "graphic_overlaps_caption"

    def audit_plan(self, chapters, captions, faces=None):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            (work / "hf_app/assets/example-card.svg").write_text(
                '<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
            write_simple_plan(work, chapters=chapters, captions=captions)
            compiler.compile_project(work)
            if faces:
                write_faces(work, faces)
            report, path = audit.audit_project(work)
            return report, audit.compact_audit_report(report, path)

    def overlaps(self, report):
        return [f for f in report["findings"] if f["code"] == self.CODE]

    @staticmethod
    def callout_chapter(top=1120, at=2.0, left=120):
        return [{"id": "ch1", "kind": "section", "start": 0, "duration": 12, "heading": "Tips",
                 "callout": {"text": "Try this", "left": left, "top": top, "at": at}}]

    def test_callout_collision_without_faces_is_an_advisory(self):
        report, compact = self.audit_plan(
            self.callout_chapter(), [{"start": 1.0, "end": 3.0, "text": "Make your story"}])
        hits = self.overlaps(report)
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["severity"], "warning")
        self.assertEqual(hits[0]["chapter"], "ch1")
        self.assertEqual(hits[0]["time"], 2.0)
        details = hits[0]["details"]
        self.assertEqual((details["graphic_id"], details["graphic_kind"]), ("ch1-callout", "callout"))
        self.assertEqual((details["caption_id"], details["caption_text"]), ("cap-01", "Make your story"))
        self.assertEqual((details["overlap_start"], details["overlap_end"]), (2.0, 3.0))
        self.assertEqual(details["caption_box"], plan_model.caption_box("Make your story"))
        self.assertEqual((details["graphic_box"]["x"], details["graphic_box"]["y"]), (120.0, 1120.0))
        self.assertTrue(details["approximate"])
        # Advisory only, and never presented as a face-geometry check.
        self.assertTrue(report["ok"])
        self.assertEqual(report["geometry"], {"checked": False, "source": "none", "errors": 0,
                                              "warnings": 0, "findings": []})
        self.assertEqual(set(compact), {"ok", "mode", "counts", "geometry", "report_path"})
        self.assertEqual(compact["counts"], report["counts"])
        self.assertEqual(report["counts"]["warnings"],
                         sum(f["severity"] == "warning" for f in report["findings"]))

    def test_card_collision_uses_global_chapter_time(self):
        chapters = [
            {"id": "intro", "kind": "section", "start": 0, "duration": 4, "heading": "Intro"},
            {"id": "proof", "kind": "card", "start": 4, "duration": 8, "heading": "Proof",
             "card": {"src": "example-card.svg", "left": 200, "top": 900,
                      "width": 500, "height": 400, "at": 1.0}},
        ]
        report, _ = self.audit_plan(chapters, [
            {"start": 1.0, "end": 2.0, "text": "Before the card"},
            {"start": 4.5, "end": 6.0, "text": "During the card"},
        ])
        hits = self.overlaps(report)
        self.assertEqual([h["details"]["graphic_id"] for h in hits], ["proof-card"])
        self.assertEqual(hits[0]["details"]["caption_id"], "cap-02")
        self.assertEqual((hits[0]["details"]["overlap_start"], hits[0]["details"]["overlap_end"]),
                         (5.0, 6.0))

    def test_spatially_separate_graphic_is_clear(self):
        caption = {"start": 1.0, "end": 5.0, "text": "Make your story"}
        box = plan_model.caption_box(caption["text"])
        for top, left in ((700, 120), (box["y"] + box["h"], 120), (1120, box["x"] + box["w"])):
            with self.subTest(top=top, left=left):
                report, _ = self.audit_plan(self.callout_chapter(top=top, left=left), [caption])
                self.assertEqual(self.overlaps(report), [])

    def test_different_or_touching_times_are_clear(self):
        for at in (3.0, 5.0):
            with self.subTest(at=at):
                report, _ = self.audit_plan(
                    self.callout_chapter(at=at), [{"start": 1.0, "end": 3.0, "text": "Make your story"}])
                self.assertEqual(self.overlaps(report), [])

    def test_warning_stays_outside_checked_face_geometry(self):
        report, _ = self.audit_plan(
            self.callout_chapter(), [{"start": 1.0, "end": 3.0, "text": "Make your story"}],
            faces=[{"time": 0.0, "faces": [{"x": 440.0, "y": 1600.0, "w": 100.0, "h": 100.0}]}])
        self.assertTrue(report["geometry"]["checked"])
        self.assertEqual(len(self.overlaps(report)), 1)
        self.assertNotIn(self.CODE, [f["code"] for f in report["geometry"]["findings"]])

    def test_invalid_plan_reports_errors_without_layout_estimates(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            chapters = self.callout_chapter()
            chapters[0]["callout"]["left"] = "wide"
            write_simple_plan(work, chapters=chapters)
            report, _ = audit.audit_project(work)
        self.assertFalse(report["ok"])
        self.assertEqual(self.overlaps(report), [])


class PrepFramingTests(unittest.TestCase):
    def test_resolve_framing_falls_back_when_opencv_is_unavailable(self):
        with tempfile.TemporaryDirectory() as temp:
            meta = {"width": 640, "height": 360, "duration": 2.0, "has_audio": False}
            with patch.object(framing, "cv2_available", return_value=False):
                crop, faces_doc, warnings, details = reel._resolve_framing(
                    temp, Path(temp) / "video.mp4", meta, "auto", None, 1.0)
            self.assertTrue(details["used_fallback"])
            self.assertEqual(crop, reel._center_crop_even(640, 360))
            self.assertFalse(faces_doc["summary"]["has_faces"])
            self.assertTrue(any("OpenCV" in warning for warning in warnings))
            self.assertTrue(details["detector"], "unavailable")

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                         "FFmpeg/FFprobe not installed")
    def test_prep_auto_with_face_boxes_and_faces_command(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            video = base / "input.mp4"
            subprocess.run([
                "ffmpeg", "-v", "error", "-f", "lavfi",
                "-i", "testsrc2=size=640x360:rate=30", "-t", "2", "-an",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video)
            ], check=True, capture_output=True)
            boxes = base / "boxes.json"
            boxes.write_text(json.dumps({
                "version": 1, "coordinate_space": "source_pixels",
                "source": {"width": 640, "height": 360},
                "samples": [
                    {"time": 0.0, "faces": [{"x": 420, "y": 70, "w": 80, "h": 90}]},
                    {"time": 1.0, "faces": [{"x": 420, "y": 70, "w": 80, "h": 90}]},
                ],
            }), encoding="utf-8")
            work = base / "work"
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                reel.cmd_prep(str(video), str(work), compact=False, quiet=True,
                              framing="auto", face_boxes=str(boxes), face_fps=None)
            prep = json.loads((work / "prep.json").read_text())
            printed = json.loads(out.getvalue())
            self.assertEqual(prep, printed)
            self.assertEqual(prep["framing"]["mode"], "auto")
            self.assertEqual(prep["framing"]["detector"], "supplied")
            self.assertFalse(prep["framing"]["used_fallback"])
            self.assertTrue(prep["framing"]["has_faces"])
            center_x = framing.center_crop_window(640, 360)["x"]
            self.assertGreater(prep["framing"]["crop_window"]["x"], center_x)
            self.assertEqual(len(prep["starter_index_sha256"]), 64)
            self.assertTrue((work / "faces.json").is_file())
            faces_doc = json.loads((work / "faces.json").read_text())
            self.assertTrue(faces_doc["summary"]["has_faces"])
            self.assertGreater(faces_doc["summary"]["safe_zoom_max"], 1.0)
            face = faces_doc["samples"][0]["faces"][0]
            self.assertIn("protected", face)
            self.assertGreater(face["w"], 0)
            # Geometry audit sees the prepared faces and passes without captions.
            audit_report, _ = audit.audit_project(work)
            self.assertTrue(audit_report["geometry"]["checked"])
            self.assertTrue(audit_report["ok"], audit_report["findings"])

            # `faces` treats supplied boxes as normalized 1080x1920 image space.
            sampled = base / "sampled.json"
            sampled.write_text(json.dumps({
                "version": 1, "coordinate_space": "normalized",
                "samples": [{"time": 0.0, "faces": [
                    {"x": 0.4, "y": 0.3, "w": 0.2, "h": 0.2}
                ]}],
            }), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                reel.cmd_faces(str(work), face_boxes=str(sampled), compact=True)
            printed = json.loads(out.getvalue())
            self.assertTrue(printed["ok"])
            face_doc = json.loads((work / "faces.json").read_text())
            face = face_doc["samples"][0]["faces"][0]
            self.assertEqual((face["x"], face["y"], face["w"], face["h"]),
                             (432.0, 576.0, 216.0, 384.0))
            self.assertEqual(face["protected"]["h"], round(384.0 * 1.9, 3))


if __name__ == "__main__":
    unittest.main()
