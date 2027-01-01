"""Declarative edit-plan, transcript, compiler, and static-audit tests."""

import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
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
import transcript as transcript_mod


def base_plan(duration=12):
    return {
        "version": 1,
        "duration": duration,
        "chapters": [
            {"id": "ch1", "kind": "hook", "start": 0, "duration": 4,
             "title": "Make your\nstory count", "accent": "story",
             "stickers": [{"src": "sticker-star.svg", "left": 170, "top": 610,
                           "width": 100, "height": 100, "at": 0.2}]},
            {"id": "ch2", "kind": "list", "start": 4, "duration": 5,
             "heading": "Three tips", "heading_at": 0.1, "accent": "tips",
             "items": [{"text": "Keep it simple", "at": 0.5, "highlight": "simple"},
                       {"text": "Show proof", "at": 2.0}],
             "callout": {"text": "Save this", "left": 700, "top": 500,
                         "width": 300, "at": 4.0}},
            {"id": "ch3", "kind": "card", "start": 9, "duration": 3,
             "heading": "Try it", "card": {"src": "sticker-star.svg", "left": 90,
                                           "top": 1000, "width": 500, "height": 400}},
        ],
        "captions": [
            {"start": 0.2, "end": 1.4, "text": "Make your story", "accent": "story"},
            {"start": 1.5, "end": 3.0, "text": "Count on this"},
        ],
        "zooms": [{"start": 2.0, "end": 5.0, "scale": 1.05}],
    }


def make_work(base, duration=12, has_audio=True, starter=True):
    work = Path(base)
    work.mkdir(parents=True, exist_ok=True)
    reel.stage_template(work / "hf_app", duration=duration, has_audio=has_audio)
    (work / "hf_app/assets/source.mp4").write_bytes(b"placeholder media")
    index_hash = hashlib.sha256((work / "hf_app/index.html").read_bytes()).hexdigest()
    (work / "prep.json").write_text(json.dumps({
        "duration": duration, "has_audio": has_audio,
        "starter_index_sha256": index_hash if starter else None,
    }), encoding="utf-8")
    return work


class TranscriptAndPlanTests(unittest.TestCase):
    def test_phrase_transcript_init_balances_beats_and_never_invents_accents(self):
        text = "start - end  phrase\n# comment\n\n0.0 - 4.0  One two three four five\n4.0 - 6.0  Six seven\n"
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "script.txt"
            path.write_text(text, encoding="utf-8")
            transcript, findings = transcript_mod.load_transcript(path, duration=6)
            self.assertEqual(findings, [])
            beats = transcript_mod.build_captions_from_transcript(transcript)
            self.assertEqual([len(b["text"].split()) for b in beats], [3, 2, 2])
            self.assertEqual(beats[0]["start"], 0.0)
            self.assertAlmostEqual(beats[-1]["end"], 6.0, places=3)
            self.assertTrue(all(set(b) == {"start", "end", "text"} for b in beats))

            work = make_work(Path(temp) / "work", duration=6)
            info = plan_model.plan_init(work, transcript_path=path)
            plan = json.loads((work / "edit-plan.json").read_text())
            self.assertEqual(info["captions"], 3)
            self.assertEqual(len(plan["chapters"]), 1)
            self.assertTrue(plan_model.validate_plan(plan, prep_duration=6) == [])
            self.assertTrue(all("accent" not in beat for beat in plan["captions"]))
            self.assertTrue(info["transcript"]["estimated_inner_timings"])
            with self.assertRaises(FileExistsError):
                plan_model.plan_init(work, transcript_path=path)
            plan_model.plan_init(work, transcript_path=path, force=True)

    def test_srt_cues_seed_and_audit_phrase_captions(self):
        text = ("1\n00:00:00,125 --> 00:00:03,500\nCheck the dial,\nthen wait.\n\n"
                "2\n00:00:04,050 --> 00:00:05,900\nCafé ready!")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "script.SRT"
            path.write_bytes(text.replace("\n", "\r\n").encode("utf-8-sig"))
            work = make_work(Path(temp) / "work", duration=6)
            info = plan_model.plan_init(work, transcript_path=path)
            self.assertEqual(info["transcript"]["phrases"], 2)
            self.assertTrue(info["transcript"]["estimated_inner_timings"])
            beats = json.loads((work / "edit-plan.json").read_text(encoding="utf-8"))["captions"]
            self.assertEqual([b["text"] for b in beats], ["Check the dial,", "then wait.", "Café ready!"])
            self.assertTrue(all("accent" not in b for b in beats))
            self.assertEqual((beats[0]["start"], beats[1]["end"]), (0.125, 3.5))
            self.assertEqual(beats[0]["end"], beats[1]["start"])
            self.assertEqual((beats[2]["start"], beats[2]["end"]), (4.05, 5.9))
            compiler.compile_project(work)
            report, _ = audit.audit_project(work, transcript_path=path)
            self.assertTrue(report["ok"], report["findings"])

    def test_srt_ranges_reuse_transcript_checks_with_source_lines(self):
        text = ("7\n01:02:03,004 --> 01:02:04,000\nFirst\n\n"
                "8\n01:02:03,900 --> 01:02:05,000\nNext\n\n"
                "9\n01:02:05,000 --> 01:02:04,500\nLast\n")
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "script.srt"
            path.write_bytes(text.encode("utf-8"))
            transcript, findings = transcript_mod.load_transcript(path, duration=3724)
            self.assertEqual(transcript["phrases"][0]["start"], 3723.004)
            self.assertEqual([(f["line"], f["code"]) for f in findings], [
                (6, "transcript_out_of_order"), (6, "transcript_out_of_bounds"),
                (10, "transcript_invalid_time"), (10, "transcript_out_of_bounds"),
            ])

    def test_bad_srt_cues_do_not_silently_seed_a_partial_plan(self):
        cue = "1\n00:00:00,000 --> 00:00:01,000\nFirst"
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "script.srt"
            work = make_work(Path(temp) / "work")
            for text in ("", cue + "\n\n2\n00:00:60,000 --> 00:01:01,000\nNext",
                         cue + "\n\n2\n00:00:01,000 --> 00:00:02,000\n",
                         cue + "\n2\n00:00:01,000 --> 00:00:02,000\nNext"):
                with self.subTest(text=text):
                    path.write_text(text, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "Transcript has validation errors"):
                        plan_model.plan_init(work, transcript_path=path)
                    self.assertFalse((work / "edit-plan.json").exists())

    def test_word_transcript_uses_exact_timings(self):
        data = {"version": 1, "words": [
            {"text": "One", "start": 0.1, "end": 0.4},
            {"text": "two", "start": 0.5, "end": 0.8},
            {"text": "three", "start": 0.9, "end": 1.2},
            {"text": "four", "start": 1.3, "end": 1.6},
            {"text": "five", "start": 1.7, "end": 2.0},
        ]}
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "words.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            transcript, findings = transcript_mod.load_transcript(path, duration=3)
            self.assertEqual(findings, [])
            beats = transcript_mod.build_captions_from_transcript(transcript)
            self.assertEqual([len(b["text"].split()) for b in beats], [3, 2])
            self.assertEqual((beats[0]["start"], beats[0]["end"]), (0.1, 1.2))
            self.assertEqual((beats[1]["start"], beats[1]["end"]), (1.3, 2.0))

    def test_transcript_validation_errors_are_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            bad = Path(temp) / "bad.txt"
            bad.write_text("not a timed line\n2 - 1 backwards\n", encoding="utf-8")
            transcript, findings = transcript_mod.load_transcript(bad, duration=3)
            codes = {f["code"] for f in findings}
            self.assertIsNotNone(transcript)
            self.assertIn("transcript_invalid_format", codes)
            self.assertIn("transcript_invalid_time", codes)
            transcript, findings = transcript_mod.load_transcript(Path(temp) / "missing.txt")
            self.assertEqual(findings[0]["code"], "transcript_missing")
            word_bad = Path(temp) / "bad.json"
            word_bad.write_text(json.dumps({"version": 1, "words": [
                {"text": "Hi", "start": 2.0, "end": 1.0},
                {"text": "there", "start": 0.5, "end": 0.8},
                {"text": "late", "start": 1.5, "end": 2.5},
            ]}), encoding="utf-8")
            _, findings = transcript_mod.load_transcript(word_bad, duration=1)
            codes = {f["code"] for f in findings}
            self.assertIn("transcript_invalid_time", codes)
            self.assertIn("transcript_out_of_order", codes)
            self.assertIn("transcript_out_of_bounds", codes)

    def test_plan_validation_reports_stable_codes(self):
        plan = base_plan()
        plan["extra"] = True
        plan["duration"] = 12.2
        plan["chapters"][0]["duration"] = 4.2
        plan["chapters"][1]["start"] = 4.5
        plan["chapters"][2]["duration"] = 2.5
        plan["chapters"][2]["card"]["at"] = 0.8
        plan["captions"][0]["text"] = "Make your story count today"
        plan["captions"][1]["start"] = 1.0
        plan["captions"][1]["accent"] = "missing"
        plan["zooms"] = [
            {"start": 1.0, "end": 5.0, "scale": 1.09},
            {"start": 5.0, "end": 6.0, "scale": 1.02},
            {"start": 12.1, "scale": 1.03},
        ]
        plan["chapters"][2]["card"]["src"] = "../secret.png"
        code_set = {f["code"] for f in plan_model.validate_plan(plan, prep_duration=12)}
        for code in ("schema_unknown_field", "plan_duration_mismatch", "chapter_timeline_gap",
                     "chapter_timeline_overlap", "chapter_timeline_coverage",
                     "caption_word_count", "caption_overlap", "caption_accent_not_found",
                     "zoom_scale_above_style_max", "zoom_overlap", "zoom_out_of_bounds",
                     "asset_path_traversal", "closing_hold_too_short"):
            self.assertIn(code, code_set, code)

    def test_plan_validation_accepts_base_plan_and_warns_on_sentence_case(self):
        self.assertEqual(plan_model.validate_plan(base_plan(), prep_duration=12), [])
        plan = base_plan()
        plan["captions"][0]["text"] = "make your story"
        plan["captions"][0]["accent"] = "story"
        findings = plan_model.validate_plan(plan, prep_duration=12)
        self.assertEqual([f["code"] for f in findings], ["caption_sentence_case"])
        self.assertEqual(findings[0]["severity"], "warning")

    def test_invalid_closing_chapter_cues_return_findings_not_exceptions(self):
        # The issue's minimal reproduction: invalid card.at in the final chapter.
        plan = {
            "version": 1, "duration": 12,
            "chapters": [{
                "id": "close", "kind": "card", "start": 0, "duration": 12,
                "heading": "Example",
                "card": {"src": "sticker-star.svg", "left": 80, "top": 500,
                         "width": 100, "height": 100, "at": "invalid"},
            }],
            "captions": [], "zooms": [],
        }
        findings = plan_model.validate_plan(plan, prep_duration=12)
        codes = [f["code"] for f in findings]
        self.assertIn("schema_invalid_number", codes)
        self.assertNotIn("closing_hold_too_short", codes)
        self.assertIsNone(plan_model.plan_closing_hold(plan))
        # The same guard covers heading, item, callout and sticker cues.
        mutations = [
            lambda p: p["chapters"][2].update(heading_at="invalid"),
            lambda p: p["chapters"][2].update(
                kind="list", items=[{"text": "One", "at": "invalid"}]),
            lambda p: p["chapters"][2].update(callout={
                "text": "Save this", "left": 1, "top": 1, "width": 100, "at": "invalid"}),
            lambda p: p["chapters"][2].update(stickers=[{
                "src": "sticker-star.svg", "left": 1, "top": 1,
                "width": 10, "height": 10, "at": "invalid"}]),
        ]
        for mutate in mutations:
            plan = base_plan()
            mutate(plan)
            codes = [f["code"] for f in plan_model.validate_plan(plan, prep_duration=12)]
            self.assertIn("schema_invalid_number", codes)
            self.assertNotIn("closing_hold_too_short", codes)
        # A valid plan still gets its closing-hold check.
        plan = base_plan()
        plan["chapters"][2]["card"]["at"] = 2.5
        codes = [f["code"] for f in plan_model.validate_plan(plan, prep_duration=12)]
        self.assertIn("closing_hold_too_short", codes)

    def test_asset_reference_rules(self):
        with tempfile.TemporaryDirectory() as temp:
            assets = Path(temp) / "assets"
            assets.mkdir()
            (assets / "ok.png").write_bytes(b"x")
            self.assertEqual(plan_model.validate_asset_ref("ok.png", assets), ("ok.png", None))
            cases = {
                "https://example.com/a.png": "asset_external_url",
                "/etc/passwd": "asset_absolute_path",
                "../x.png": "asset_path_traversal",
                "./x.png": "asset_invalid_path",
                "missing.png": "asset_missing",
            }
            for ref, code in cases.items():
                self.assertEqual(plan_model.validate_asset_ref(ref, assets)[1][0], code, ref)


class CompilerTests(unittest.TestCase):
    def write_plan(self, work, plan):
        (work / "edit-plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")

    def test_minimal_example_compiles_and_audits_with_silent_footage(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work", duration=12, has_audio=False)
            example = SKILL / "resources/examples/minimal-edit-plan.json"
            shutil.copyfile(example, work / "edit-plan.json")
            plan = json.loads(example.read_text(encoding="utf-8"))
            self.assertEqual(plan_model.validate_plan(plan, prep_duration=12), [])
            self.assertTrue(plan["captions"])
            self.assertTrue(plan["zooms"])
            compiled, _ = compiler.compile_project(work)
            self.assertTrue(compiled["ok"])
            report, _ = audit.audit_project(work)
            self.assertEqual(report["mode"], "plan")
            self.assertTrue(report["ok"], report["findings"])

    def test_reserved_chapter_ids_fail_before_changing_generated_files(self):
        schema = json.loads((SKILL / "resources/edit-plan.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(set(schema["$defs"]["slug"]["not"]["enum"]),
                         plan_model.RESERVED_CHAPTER_IDS)
        for cid in sorted(plan_model.RESERVED_CHAPTER_IDS):
            with self.subTest(chapter_id=cid), tempfile.TemporaryDirectory() as temp:
                work = make_work(Path(temp) / "work")
                plan = base_plan()
                plan["chapters"][0]["id"] = cid
                self.write_plan(work, plan)
                before = {p.relative_to(work): p.read_bytes()
                          for p in (work / "hf_app").rglob("*") if p.is_file()}
                with self.assertRaises(ValueError):
                    compiler.compile_project(work, force=True)
                report = json.loads((work / "compile-report.json").read_text(encoding="utf-8"))
                self.assertIn("chapter_id_reserved", {f["code"] for f in report["errors"]})
                after = {p.relative_to(work): p.read_bytes()
                         for p in (work / "hf_app").rglob("*") if p.is_file()}
                self.assertEqual(before, after)
                self.assertFalse((work / ".reel-generated.json").exists())

    def test_invalid_manifest_paths_cannot_delete_or_overwrite_files_even_with_force(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            self.write_plan(work, base_plan())
            compiler.compile_project(work)
            sentinel = work / "keep-me.txt"
            sentinel.write_bytes(b"Keep this user file")
            manifest_path = work / ".reel-generated.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            before = {p.relative_to(work): p.read_bytes()
                      for p in (work / "hf_app").rglob("*") if p.is_file()}
            changed = base_plan()
            changed["chapters"][0]["title"] = "Changed story"
            self.write_plan(work, changed)
            bad_paths = [
                "../keep-me.txt", "compositions/../../keep-me.txt", str(sentinel.resolve()),
                "/tmp/keep-me.txt", "C:/keep-me.txt", "C:keep-me.txt", "\\\\host/share/file.html",
                "compositions\\ch1.html", "./index.html", "compositions/../index.html",
                "compositions//ch1.html", "assets/source.mp4", "index.html:stream", "",
            ]
            for relative in bad_paths:
                for force in (False, True):
                    with self.subTest(path=relative, force=force):
                        bad = copy.deepcopy(manifest)
                        bad["files"][relative] = hashlib.sha256(sentinel.read_bytes()).hexdigest()
                        manifest_path.write_text(json.dumps(bad), encoding="utf-8")
                        manifest_bytes = manifest_path.read_bytes()
                        with self.assertRaises(ValueError):
                            compiler.compile_project(work, force=force)
                        self.assertEqual(sentinel.read_bytes(), b"Keep this user file")
                        self.assertEqual(manifest_path.read_bytes(), manifest_bytes)
                        self.assertEqual(before, {p.relative_to(work): p.read_bytes()
                                                 for p in (work / "hf_app").rglob("*") if p.is_file()})
                        report = json.loads((work / "compile-report.json").read_text(encoding="utf-8"))
                        self.assertEqual(report["errors"][0]["code"], "manifest_invalid")
                        self.assertEqual(list(work.glob(".compile-stage-*")), [])

    def test_linked_compositions_directory_cannot_escape_project(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            work = make_work(base / "work")
            self.write_plan(work, base_plan())
            compiler.compile_project(work)
            compositions = work / "hf_app/compositions"
            outside = base / "outside"
            shutil.copytree(compositions, outside)
            compositions.rename(work / "hf_app/saved-compositions")
            if os.name == "nt":
                import _winapi
                _winapi.CreateJunction(str(outside), str(compositions))
            else:
                compositions.symlink_to(outside, target_is_directory=True)
            try:
                before = {p.name: p.read_bytes() for p in outside.iterdir()}
                for force in (False, True):
                    with self.subTest(force=force), self.assertRaises(ValueError):
                        compiler.compile_project(work, force=force)
                self.assertEqual(before, {p.name: p.read_bytes() for p in outside.iterdir()})
            finally:
                if os.name == "nt":
                    os.rmdir(compositions)
                else:
                    compositions.unlink()

    def test_invalid_manifest_hash_is_rejected_before_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            self.write_plan(work, base_plan())
            compiler.compile_project(work)
            target = work / "hf_app/index.html"
            before = target.read_bytes()
            manifest_path = work / ".reel-generated.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["files"]["index.html"] = "invalid hash"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaises(ValueError):
                compiler.compile_project(work, force=True)
            self.assertEqual(target.read_bytes(), before)

    def test_compile_generates_deterministic_html_manifest_and_recompiles(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            self.write_plan(work, base_plan())
            report, path = compiler.compile_project(work)
            self.assertTrue(report["ok"])
            self.assertTrue(path.is_file())
            self.assertEqual(report["written"], sorted([
                "compositions/captions.html", "compositions/ch1.html",
                "compositions/ch2.html", "compositions/ch3.html", "index.html",
            ]))
            manifest = json.loads((work / ".reel-generated.json").read_text())
            self.assertEqual(manifest["plan_sha256"],
                             hashlib.sha256((work / "edit-plan.json").read_bytes()).hexdigest())
            for relative, digest in manifest["files"].items():
                self.assertEqual(hashlib.sha256((work / "hf_app" / relative).read_bytes()).hexdigest(),
                                 digest)
            index = (work / "hf_app/index.html").read_text()
            self.assertIn('data-duration="12"', index)
            self.assertIn('data-composition-src="compositions/ch1.html"', index)
            self.assertIn('src="assets/source.mp4"', index)
            self.assertIn("tl.fromTo('#video-stage',{scale:1},{scale:1.05,duration:0.22,ease:'power2.out'},2)",
                          index)
            self.assertIn("tl.to('#video-stage',{scale:1,duration:0.22,ease:'power2.out'},5)", index)
            captions_html = (work / "hf_app/compositions/captions.html").read_text()
            self.assertIn("Make your <span class=\"accent\">story</span>", captions_html)
            self.assertIn(".caption{top:1130px;left:100px;right:270px;font-size:52px}", captions_html)
            hook_html = (work / "hf_app/compositions/ch1.html").read_text()
            self.assertIn('id="ch1-title" class="hook"', hook_html)
            self.assertIn("Make your<br><span class=\"accent\">story</span> count", hook_html)
            list_html = (work / "hf_app/compositions/ch2.html").read_text()
            self.assertIn("Keep it <span class=\"hl\">simple</span>", list_html)
            self.assertIn("data-start=\"0.5\"", list_html)
            card_html = (work / "hf_app/compositions/ch3.html").read_text()
            self.assertIn('class="proof"', card_html)

            again, _ = compiler.compile_project(work)
            self.assertEqual(again["written"], [])
            self.assertEqual(again["unchanged"], report["generated"])
            self.assertNotIn("Starter", (work / "compile-report.json").read_text())

            changed = base_plan()
            changed["chapters"][1]["heading"] = "Two tips"
            self.write_plan(work, changed)
            third, _ = compiler.compile_project(work)
            self.assertIn("compositions/ch2.html", third["written"])
            self.assertIn("compositions/ch1.html", third["unchanged"])

            shortened = base_plan()
            shortened["chapters"] = shortened["chapters"][:2]
            shortened["chapters"][1]["duration"] = 8
            shortened["zooms"] = []
            shortened["captions"][1]["end"] = 2.5
            self.write_plan(work, shortened)
            fourth, _ = compiler.compile_project(work)
            self.assertEqual(fourth["removed"], ["compositions/ch3.html"])
            self.assertFalse((work / "hf_app/compositions/ch3.html").exists())

    def test_failed_apply_restores_previous_generated_project(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            self.write_plan(work, base_plan())
            compiler.compile_project(work)
            manifest_path = work / ".reel-generated.json"
            original_manifest_bytes = manifest_path.read_bytes()
            original_manifest = json.loads(original_manifest_bytes.decode("utf-8"))
            original_generated = {
                relative: (work / "hf_app" / relative).read_bytes()
                for relative in original_manifest["files"]
            }
            user_file = work / "hf_app/user-authored.txt"
            user_file.write_bytes(b"Keep this user-authored file\n")

            changed = base_plan()
            changed["chapters"][0]["title"] = "Fresh\nstory update"
            changed["chapters"][1]["heading"] = "Two tips"
            changed["chapters"] = changed["chapters"][:2] + [
                {"id": "ch4", "kind": "section", "start": 9, "duration": 3,
                 "heading": "Next step"}
            ]
            self.write_plan(work, changed)
            manifest_target = work.resolve() / ".reel-generated.json"
            observed = {}
            real_replace = os.replace

            def fail_manifest_once(src, dst):
                if not observed.get("triggered") and Path(dst) == manifest_target:
                    observed["triggered"] = True
                    observed["new_written"] = (
                        (work / "hf_app/compositions/ch4.html").is_file())
                    observed["obsolete_removed"] = not (
                        work / "hf_app/compositions/ch3.html").exists()
                    observed["updated_written"] = (
                        (work / "hf_app/compositions/ch1.html").read_bytes()
                        != original_generated["compositions/ch1.html"])
                    raise OSError("simulated manifest replacement failure")
                return real_replace(src, dst)

            with patch.object(compiler.os, "replace", side_effect=fail_manifest_once):
                with self.assertRaisesRegex(OSError, "simulated manifest replacement failure"):
                    compiler.compile_project(work)

            self.assertTrue(observed.get("triggered"))
            self.assertTrue(observed.get("new_written"),
                            "new composition should be written before manifest replacement")
            self.assertTrue(observed.get("obsolete_removed"),
                            "obsolete composition should be removed before manifest replacement")
            self.assertTrue(observed.get("updated_written"),
                            "updated composition should be written before manifest replacement")
            self.assertEqual(manifest_path.read_bytes(), original_manifest_bytes)
            for relative, original_bytes in original_generated.items():
                self.assertEqual((work / "hf_app" / relative).read_bytes(), original_bytes, relative)
            self.assertTrue((work / "hf_app/compositions/ch3.html").is_file())
            self.assertFalse((work / "hf_app/compositions/ch4.html").exists())
            self.assertEqual(user_file.read_bytes(), b"Keep this user-authored file\n")
            self.assertEqual(list(work.glob(".compile-stage-*")), [])
            self.assertFalse((work / ".reel-generated.json.restore").exists())
            self.assertFalse((work / "hf_app/compositions/ch3.html.restore").exists())

    def test_overwrite_protection_and_force(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            self.write_plan(work, base_plan())
            compiler.compile_project(work)
            target = work / "hf_app/compositions/ch2.html"
            edited = target.read_text() + "\n<!-- user edit -->"
            target.write_text(edited, encoding="utf-8")
            changed = base_plan()
            changed["chapters"][1]["heading"] = "Changed tips"
            self.write_plan(work, changed)
            with self.assertRaises(FileExistsError) as failure:
                compiler.compile_project(work)
            self.assertIn("compositions/ch2.html", str(failure.exception))
            self.assertEqual(target.read_text(), edited)
            report = json.loads((work / "compile-report.json").read_text())
            self.assertFalse(report["ok"])
            self.assertEqual(report["errors"][0]["code"], "compile_overwrite_refused")
            self.assertEqual(report["conflicts"], ["compositions/ch2.html"])
            forced, _ = compiler.compile_project(work, force=True)
            self.assertTrue(forced["ok"])
            self.assertIn("compositions/ch2.html", forced["written"])
            self.assertNotIn("user edit", target.read_text())

    def test_first_compile_refuses_unmarked_hand_authored_index(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work", starter=False)
            (work / "hf_app/index.html").write_text("<main>hand authored</main>", encoding="utf-8")
            self.write_plan(work, base_plan())
            with self.assertRaises(FileExistsError):
                compiler.compile_project(work)
            self.assertEqual((work / "hf_app/index.html").read_text(), "<main>hand authored</main>")
            compiler.compile_project(work, force=True)
            self.assertIn('data-composition-id="main"', (work / "hf_app/index.html").read_text())

    def test_compile_reports_plan_errors_and_does_not_write_html(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            plan = base_plan()
            plan["captions"][0]["start"] = 99
            self.write_plan(work, plan)
            with self.assertRaises(ValueError):
                compiler.compile_project(work)
            report = json.loads((work / "compile-report.json").read_text())
            self.assertFalse(report["ok"])
            self.assertTrue(report["errors"])
            self.assertFalse((work / ".reel-generated.json").exists())
            self.assertNotIn("compositions", (work / "compile-report.json").read_text())

    def test_compile_refuses_invalid_asset_and_missing_prep(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            plan = base_plan()
            plan["chapters"][0]["stickers"][0]["src"] = "https://example.com/x.svg"
            self.write_plan(work, plan)
            with self.assertRaises(ValueError):
                compiler.compile_project(work)
            self.assertEqual(json.loads((work / "compile-report.json").read_text())["errors"][0]["code"],
                             "asset_external_url")
            with tempfile.TemporaryDirectory() as empty:
                self.write_plan(Path(empty), base_plan())
                with self.assertRaises(FileNotFoundError):
                    compiler.compile_project(Path(empty))
                report = json.loads((Path(empty) / "compile-report.json").read_text())
                self.assertEqual(report["errors"][0]["code"], "prep_missing")


class AuditTests(unittest.TestCase):
    def test_plan_audit_and_transcript_timing_checks(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            (work / "edit-plan.json").write_text(json.dumps(base_plan(), indent=2), encoding="utf-8")
            compiler.compile_project(work)
            report, report_path = audit.audit_project(work)
            self.assertTrue(report["ok"], report["findings"])
            self.assertEqual(report["mode"], "plan")
            self.assertEqual(report["counts"]["errors"], 0)
            self.assertEqual(report["geometry"],
                             {"checked": False, "source": "none", "errors": 0,
                              "warnings": 0, "findings": []})
            self.assertTrue(report_path.is_file() is False)  # written by cmd_audit, not audit_project

            transcript_path = Path(temp) / "words.json"
            transcript_path.write_text(json.dumps({"version": 1, "words": [
                {"text": "Make", "start": 0.5, "end": 0.7},
                {"text": "your", "start": 0.7, "end": 0.9},
                {"text": "story", "start": 0.9, "end": 1.1},
                {"text": "Count", "start": 1.5, "end": 1.8},
                {"text": "on", "start": 1.8, "end": 2.0},
                {"text": "this", "start": 2.0, "end": 2.2},
            ]}), encoding="utf-8")
            report, _ = audit.audit_project(work, transcript_path=transcript_path)
            codes = [f["code"] for f in report["findings"]]
            self.assertIn("caption_timing_mismatch", codes)
            self.assertNotIn("caption_transcript_mismatch", codes)

            transcript_path.write_text(json.dumps({"version": 1, "words": [
                {"text": "Different", "start": 0.2, "end": 1.4},
            ]}), encoding="utf-8")
            report, _ = audit.audit_project(work, transcript_path=transcript_path)
            codes = [f["code"] for f in report["findings"]]
            self.assertIn("caption_transcript_mismatch", codes)
            self.assertTrue((work / "edit-plan.json").is_file())

    def test_plan_audit_phrase_transcript_boundaries_and_edit_staleness(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            (work / "edit-plan.json").write_text(json.dumps(base_plan(), indent=2), encoding="utf-8")
            compiler.compile_project(work)
            script = Path(temp) / "script.txt"
            script.write_text("0.2 - 1.4 Make your story\n1.5 - 3.0 Count on this\n", encoding="utf-8")
            report, _ = audit.audit_project(work, transcript_path=script)
            self.assertNotIn("caption_timing_outside_phrase", [f["code"] for f in report["findings"]])
            self.assertNotIn("caption_phrase_boundary_mismatch",
                             [f["code"] for f in report["findings"]])
            plan = base_plan()
            plan["chapters"][0]["title"] = "A new title"
            (work / "edit-plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
            report, _ = audit.audit_project(work)
            codes = [f["code"] for f in report["findings"]]
            self.assertIn("compile_stale", codes)
            # Editing a generated file is detected by its manifest hash.
            generated = work / "hf_app/compositions/ch1.html"
            generated.write_text(generated.read_text() + "\n<!-- modified -->\n", encoding="utf-8")
            report, _ = audit.audit_project(work)
            codes = [f["code"] for f in report["findings"]]
            self.assertIn("compiled_file_modified", codes)
            # A plan that was never compiled gets a clear warning.
            fresh = make_work(Path(temp) / "fresh")
            (fresh / "edit-plan.json").write_text(json.dumps(base_plan()), encoding="utf-8")
            report, _ = audit.audit_project(fresh)
            codes = [f["code"] for f in report["findings"]]
            self.assertIn("compile_missing", codes)
            self.assertIn("compiled_captions_mismatch", codes)

    def test_malformed_plan_captions_return_findings(self):
        valid = {"start": 0.2, "end": 2.0, "text": "Make your story"}
        cases = [
            ("number text", [{**valid, "text": 5}], "captions[0].text"),
            ("list text", [{**valid, "text": ["Make"]}], "captions[0].text"),
            ("string caption", ["Make your story"], "captions[0]"),
            ("null caption", [None], "captions[0]"),
            ("later caption", [valid, {"start": 2.5, "end": 4.0, "text": 5}], "captions[1].text"),
            ("null start", [{**valid, "start": None}], "captions[0].start"),
            ("string end", [{**valid, "end": "late"}], "captions[0].end"),
            ("missing start", [{"end": 2.0, "text": "Make your story"}], "captions[0].start"),
            ("null captions", None, "captions"),
        ]
        faces = framing.build_faces_document([{"time": 0.0, "faces": [
            {"x": 440.0, "y": 1600.0, "w": 100.0, "h": 100.0}]}], duration=12)
        for label, captions, location in cases:
            for with_faces in (False, True):
                with self.subTest(label, faces=with_faces), tempfile.TemporaryDirectory() as temp:
                    work = make_work(Path(temp) / "work")
                    plan = base_plan()
                    plan["captions"] = captions
                    (work / "edit-plan.json").write_text(json.dumps(plan), encoding="utf-8")
                    transcript_path = work / "speech.txt"
                    transcript_path.write_text("0.2 - 2.0  Make your story\n", encoding="utf-8")
                    if with_faces:
                        (work / "faces.json").write_text(json.dumps(faces), encoding="utf-8")
                    for source in (None, transcript_path):
                        report, _ = audit.audit_project(work, source)
                        self.assertFalse(report["ok"])
                        self.assertTrue(any(f["severity"] == "error" and location in f["message"]
                                            for f in report["findings"]), report["findings"])

    def test_cli_audit_writes_report_for_malformed_caption(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            plan = base_plan()
            plan["captions"] = [{"start": 0.2, "end": 2.0, "text": 5}]
            (work / "edit-plan.json").write_text(json.dumps(plan), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(SCRIPTS / "reel.py"), "audit", str(work), "--compact"],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            self.assertFalse(json.loads(result.stdout)["ok"])
            self.assertTrue((work / "audit-report.json").is_file())

    def test_cli_audit_writes_report_for_malformed_chapter_id_and_zoom_start(self):
        cases = [
            ("list chapter id", lambda plan: plan.update(chapters=[
                {"id": [], "kind": "section", "start": 0, "duration": 12}]),
             "chapter_id_invalid"),
            ("string zoom start", lambda plan: plan.update(
                zooms=[{"start": "soon", "scale": 0.5}]), "schema_invalid_number"),
            ("list zoom start", lambda plan: plan.update(
                zooms=[{"start": [], "scale": 0.5}]), "schema_invalid_number"),
        ]
        for label, mutate, code in cases:
            with self.subTest(label), tempfile.TemporaryDirectory() as temp:
                work = make_work(Path(temp) / "work")
                plan = base_plan()
                mutate(plan)
                (work / "edit-plan.json").write_text(json.dumps(plan), encoding="utf-8")
                result = subprocess.run(
                    [sys.executable, str(SCRIPTS / "reel.py"), "audit", str(work), "--compact"],
                    capture_output=True, text=True)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse(json.loads(result.stdout)["ok"])
                report_path = work / "audit-report.json"
                self.assertTrue(report_path.is_file())
                report = json.loads(report_path.read_text(encoding="utf-8"))
                self.assertFalse(report["ok"])
                self.assertIn(code, [f["code"] for f in report["findings"]])
                for finding in report["findings"]:
                    if "chapter" in finding:
                        self.assertIsInstance(finding["chapter"], str)
                    if "time" in finding:
                        self.assertIsInstance(finding["time"], (int, float))

    def test_cli_audit_malformed_chapter_id_preserves_face_geometry_findings(self):
        faces = framing.build_faces_document([{"time": 0.0, "faces": [
            {"x": 400.0, "y": 380.0, "w": 100.0, "h": 100.0}
        ]}], duration=12)
        for chapter_id in ([], {"bad": "id"}, 7):
            with self.subTest(chapter_id=chapter_id), tempfile.TemporaryDirectory() as temp:
                work = make_work(Path(temp) / "work")
                plan = base_plan()
                plan["chapters"][0]["id"] = chapter_id
                (work / "edit-plan.json").write_text(json.dumps(plan), encoding="utf-8")
                (work / "faces.json").write_text(json.dumps(faces), encoding="utf-8")
                result = subprocess.run(
                    [sys.executable, str(SCRIPTS / "reel.py"), "audit", str(work), "--compact"],
                    capture_output=True, text=True)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse(json.loads(result.stdout)["ok"])
                report = json.loads((work / "audit-report.json").read_text(encoding="utf-8"))
                self.assertFalse(report["ok"])
                self.assertIn("chapter_id_invalid", {f["code"] for f in report["findings"]})
                geometry = report["geometry"]
                self.assertEqual(set(geometry), {"checked", "source", "errors", "warnings", "findings"})
                self.assertTrue(geometry["checked"])
                hits = [f for f in geometry["findings"] if f["code"] == "top_graphic_overlaps_head"]
                self.assertTrue(hits, geometry)
                self.assertNotIn("chapter", hits[0])
                for item in report["findings"]:
                    if "chapter" in item:
                        self.assertIsInstance(item["chapter"], str)
                    if "time" in item:
                        self.assertTrue(transcript_mod.is_number(item["time"]))

    def test_hand_authored_html_static_audit_findings(self):
        with tempfile.TemporaryDirectory() as temp:
            hf_app = Path(temp) / "hf_app"
            (hf_app / "compositions").mkdir(parents=True)
            (hf_app / "assets").mkdir()
            (hf_app / "assets/source.mp4").write_bytes(b"x")
            (hf_app / "assets/ok.svg").write_bytes(b"<svg/>")
            (hf_app / "compositions/ch1.html").write_text("""<template><style>
            .caption{top:1130px;left:100px;right:270px;font-size:52px}
            .hook{top:360px;left:80px;right:80px;font-size:130px}
            </style><div id="root" data-composition-id="ch1"><div class="clip" data-start="0" data-duration="4">
            <h1 id="t" class="hook">This is a hook with several words to wrap</h1>
            <div class="caption">This caption has way too many words here</div></div>
            <img src="https://example.com/a.png"><img src="../escape.png"><img src="missing.png">
            <img src="assets/ok.svg">
            <script>
            Math.random(); setTimeout(() => {}, 10); fetch('https://example.com');
            const tl=gsap.timeline({paused:true});
            tl.fromTo('#missing-target',{opacity:0},{opacity:1,duration:1},5);
            </script></div></template>""", encoding="utf-8")
            (hf_app / "index.html").write_text("""<!doctype html><html><body>
            <div id="root" data-composition-id="main" data-duration="4">
            <video id="main-video" src="assets/source.mp4"></video>
            <div id="ch1" data-composition-src="compositions/ch1.html" data-start="0"
                 data-duration="4" data-track-index="1" data-composition-id="ch1"></div>
            </div><script>const tl=gsap.timeline({paused:true});
            tl.fromTo('#video-stage',{scale:1},{scale:1.3,duration:.22},1);
            </script></body></html>""", encoding="utf-8")
            findings, result = audit.static_audit(hf_app, duration_hint=4)
            semantic = audit._caption_findings(result["captions"], 4, result["caption_source"])
            codes = {f["code"] for f in findings} | {f["code"] for f in semantic}
            for code in ("asset_external_url", "asset_path_traversal", "asset_missing",
                         "nondeterministic_random", "runtime_timer", "network_fetch",
                         "animation_target_missing", "animation_out_of_bounds",
                         "caption_word_count", "text_element_missing_id"):
                self.assertIn(code, codes, code)
            self.assertNotIn("asset_missing", [
                f["code"] for f in findings if f.get("attribute") in ("href", None)
                and "ok.svg" in f.get("message", "")
            ])
            self.assertEqual(result["captions"][0]["start"], 0)
            self.assertEqual(result["zooms"][0]["scale"], 1.3)

    def test_hand_authored_demo_template_passes_static_audit_with_media(self):
        with tempfile.TemporaryDirectory() as temp:
            hf_app = Path(temp) / "hf_app"
            reel.stage_template(hf_app, demo=True)
            (hf_app / "assets/source.mp4").write_bytes(b"x")
            findings, _ = audit.static_audit(hf_app)
            self.assertEqual(findings, [])

    def test_cli_compact_compile_and_audit(self):
        with tempfile.TemporaryDirectory() as temp:
            work = make_work(Path(temp) / "work")
            (work / "edit-plan.json").write_text(json.dumps(base_plan(), indent=2), encoding="utf-8")
            import contextlib
            import io
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                compiler_report = reel.cmd_compile(str(work), compact=True)
            printed = json.loads(out.getvalue())
            self.assertEqual(printed["generated_count"], 5)
            self.assertTrue(Path(printed["report_path"]).is_file())
            self.assertEqual(printed["report_path"], compiler_report.get("report_path", printed["report_path"]))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                report = reel.cmd_audit(str(work), compact=True)
            printed = json.loads(out.getvalue())
            self.assertTrue(printed["ok"])
            self.assertEqual(set(printed["geometry"]),
                             {"checked", "source", "errors", "warnings", "findings"})
            self.assertTrue(Path(printed["report_path"]).is_file())
            self.assertTrue(report["ok"])


if __name__ == "__main__":
    unittest.main()
