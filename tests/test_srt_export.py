"""Offline SRT sidecar export from declarative plan captions."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / ".agents/skills/reel-editor/scripts"
sys.path.insert(0, str(SCRIPTS))
import plan_model
import transcript as transcript_mod


def cue(start=0, end=1, text="Fictional cue!", **fields):
    return {"start": start, "end": end, "text": text, **fields}


class SRTExportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.work = self.root / "work"
        self.work.mkdir()
        self.plan_path = self.work / "edit-plan.json"
        self.output = self.root / "captions.srt"

    def write_plan(self, captions, duration=12):
        self.plan_path.write_text(json.dumps({"version": 1, "duration": duration,
                                              "chapters": [], "captions": captions, "zooms": []}),
                                  encoding="utf-8")
        return self.plan_path.read_bytes()

    def cli(self, *args, output=None):
        return subprocess.run([sys.executable, str(SCRIPTS / "reel.py"), "plan", "export-srt",
                               str(self.work), str(self.output if output is None else output), *args],
                              capture_output=True, text=True, encoding="utf-8", cwd=self.root)

    def test_unicode_text_order_gap_and_round_trip_without_media(self):
        captions = [cue(0.1254, 1.0015, "Café — prêt!", accent="Café"),
                    cue(2.3334, 3.9995, "नमस्ते दुनिया!"),
                    cue(3.9995, 5, "MixED Case & punctuation?")]
        original = self.write_plan(captions)
        result = self.cli("--compact")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"output_path": str(self.output), "cue_count": 3})
        self.assertEqual(len(result.stdout.splitlines()), 1)
        self.assertEqual(self.output.read_bytes().decode("utf-8"),
                         "1\n00:00:00,125 --> 00:00:01,002\nCafé — prêt!\n\n"
                         "2\n00:00:02,333 --> 00:00:04,000\nनमस्ते दुनिया!\n\n"
                         "3\n00:00:04,000 --> 00:00:05,000\nMixED Case & punctuation?\n\n")
        transcript, findings = transcript_mod.load_transcript(self.output, duration=12)
        self.assertEqual(findings, [])
        for source, restored in zip(captions, transcript["phrases"]):
            self.assertEqual(source["text"], restored["text"])
            for field in ("start", "end"):
                self.assertLessEqual(abs(source[field] - restored[field]), 0.000500001)
        self.assertEqual(original, self.plan_path.read_bytes())
        self.assertEqual(list(self.work.iterdir()), [self.plan_path])

    def test_millisecond_second_minute_hour_carry(self):
        self.write_plan([cue(0.9995, 1.001), cue(59.9995, 60.002),
                         cue(3599.9995, 3600.002)], duration=3601)
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("00:00:01,000 --> 00:00:01,001", self.output.read_text("utf-8"))
        self.assertIn("00:01:00,000 --> 00:01:00,002", self.output.read_text("utf-8"))
        self.assertIn("01:00:00,000 --> 01:00:00,002", self.output.read_text("utf-8"))
        self.assertEqual(json.loads(result.stdout)["cue_count"], 3)

    def test_invalid_input_preserves_existing_output_even_with_force(self):
        cases = [
            ([], 12, "captions"), ({}, 12, "captions"), ([None], 12, "captions[0]"),
            ([cue(text=" ")], 12, "text"), ([cue(text="bad\n\ncue")], 12, "text"),
            ([cue(text=" leading")], 12, "text"), ([cue(text="\ud800")], 12, "text"),
            ([cue(start=True)], 12, "start"),
            ([cue(start="0")], 12, "start"), ([cue(start=float("nan"))], 12, "start"),
            ([cue(end=float("inf"))], 12, "end"), ([cue(start=-0.01)], 12, "start"),
            ([cue(end=12.001)], 12, "duration"), ([cue(1, 1)], 12, "after"),
            ([cue(2, 1)], 12, "after"), ([cue(0.0001, 0.0004)], 12, "round"),
            ([cue(0, 2), cue(1.99, 3)], 12, "overlap"),
            ([cue(2, 3), cue(0, 1)], 12, "overlap"),
            ([cue()], 0, "duration"), ([cue()], float("inf"), "duration"),
            ([cue(360000, 360001)], 360002, "hour"),
        ]
        self.output.write_bytes(b"existing file")
        for captions, duration, message in cases:
            with self.subTest(captions=captions, duration=duration):
                original = self.write_plan(captions, duration)
                result = self.cli("--force")
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertIn(message, result.stderr.lower())
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(self.output.read_bytes(), b"existing file")
                self.assertEqual(self.plan_path.read_bytes(), original)
                self.assertEqual(set(self.root.iterdir()), {self.work, self.output})

    def test_missing_and_malformed_plan_are_actionable(self):
        for raw in (None, b"{invalid", b"[]", b'{"duration":12}', b"\xff"):
            with self.subTest(raw=raw):
                if raw is not None:
                    self.plan_path.write_bytes(raw)
                result = self.cli()
                self.assertEqual(result.returncode, 1)
                self.assertIn("edit-plan.json", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertFalse(self.output.exists())

    def test_explicit_suffix_and_force(self):
        self.write_plan([cue()])
        self.assertNotEqual(self.cli(output=self.root / "bad.txt").returncode, 0)
        self.assertFalse((self.root / "bad.txt").exists())
        self.output.write_bytes(b"existing")
        result = self.cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn("--force", result.stderr)
        self.assertEqual(self.output.read_bytes(), b"existing")
        self.assertEqual(self.cli("--force").returncode, 0)
        self.assertIn("Fictional cue!", self.output.read_text("utf-8"))

    def test_missing_parent_is_not_created(self):
        self.write_plan([cue()])
        result = self.cli(output=self.root / "missing" / "captions.srt")
        self.assertEqual(result.returncode, 1)
        self.assertFalse((self.root / "missing").exists())
        self.assertNotIn("Traceback", result.stderr)

    def test_atomic_replace_failure_preserves_target_and_cleans_stage(self):
        self.write_plan([cue()])
        self.output.write_bytes(b"existing")
        with patch.object(plan_model.os, "replace", side_effect=OSError("simulated replacement failure")):
            with self.assertRaisesRegex(OSError, "simulated replacement failure"):
                plan_model.plan_export_srt(self.work, self.output, force=True)
        self.assertEqual(self.output.read_bytes(), b"existing")
        self.assertEqual(set(self.root.iterdir()), {self.work, self.output})

    def test_staged_write_failure_preserves_target(self):
        self.write_plan([cue()])
        self.output.write_bytes(b"existing")
        named_temp = tempfile.NamedTemporaryFile

        @contextmanager
        def failing_writer(**kwargs):
            with named_temp(**kwargs) as writer:
                write = writer.write

                def partial_write(data):
                    write(data[:5])
                    raise OSError("simulated disk write failure")
                with patch.object(writer, "write", side_effect=partial_write):
                    yield writer

        with patch.object(plan_model.tempfile, "NamedTemporaryFile", side_effect=failing_writer):
            with self.assertRaisesRegex(OSError, "simulated disk write failure"):
                plan_model.plan_export_srt(self.work, self.output, force=True)
        self.assertEqual(self.output.read_bytes(), b"existing")
        self.assertEqual(set(self.root.iterdir()), {self.work, self.output})

    def test_output_alias_cannot_replace_input_plan(self):
        original = self.write_plan([cue()])
        os.link(self.plan_path, self.output)
        result = self.cli("--force")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("input edit-plan.json", result.stderr)
        self.assertEqual(self.plan_path.read_bytes(), original)
        self.assertEqual(self.output.read_bytes(), original)

    def test_no_force_race_does_not_clobber_concurrent_target(self):
        self.write_plan([cue()])
        link = os.link

        def racing_link(source, destination):
            Path(destination).write_bytes(b"concurrent writer")
            link(source, destination)

        with patch.object(plan_model.os, "link", side_effect=racing_link):
            with self.assertRaises(FileExistsError):
                plan_model.plan_export_srt(self.work, self.output)
        self.assertEqual(self.output.read_bytes(), b"concurrent writer")
        self.assertEqual(set(self.root.iterdir()), {self.work, self.output})


if __name__ == "__main__":
    unittest.main()
