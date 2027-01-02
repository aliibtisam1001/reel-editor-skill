"""Silence cuts: planning, frame-accurate A/V application, and retiming."""
import contextlib
import io
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / ".agents/skills/reel-editor/scripts"
sys.path.insert(0, str(SCRIPTS))
import cuts
import reel
import transcript as transcript_mod

HAS_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def document(*keep, duration=10.0, **fields):
    return {"version": 1, "source_duration": duration,
            "keep": [{"start": a, "end": b} for a, b in keep], **fields}


class TempCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def write(self, name, content):
        path = self.root / name
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")
        return path

    def cli(self, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / "reel.py"), *map(str, args)],
                              capture_output=True, text=True, encoding="utf-8", cwd=self.root)


class PlanningTests(unittest.TestCase):
    def keep(self, silences, duration=10.0, min_silence=0.6, padding=0.1):
        return [(item["start"], item["end"])
                for item in cuts.propose_cuts(silences, duration, min_silence, padding)["keep"]]

    def test_long_silences_are_cut_with_padding_and_short_ones_kept(self):
        self.assertEqual(self.keep([(2, 2.5), (4, 6)]), [(0, 4.1), (5.9, 10)])

    def test_edges_need_no_outer_padding(self):
        self.assertEqual(self.keep([(0, 2), (8, 10)]), [(1.9, 8.1)])

    def test_no_long_silence_keeps_everything(self):
        self.assertEqual(self.keep([]), [(0, 10)])

    def test_all_silent_is_refused(self):
        with self.assertRaisesRegex(ValueError, "refusing to cut the whole video"):
            self.keep([(0, 10)])

    def test_silencedetect_log_parsing(self):
        log = ("[silencedetect @ 0x1] silence_start: -0.01\n"
               "[silencedetect @ 0x1] silence_end: 1.5 | silence_duration: 1.51\n"
               "[silencedetect @ 0x1] silence_start: 9.2\n")
        self.assertEqual(cuts.parse_silences(log, 10), [(0, 1.5), (9.2, 10)])

    def test_invalid_settings(self):
        for values in ((0, 0, -30), (float("nan"), 0, -30), (0.6, -1, -30), (0.6, 0.3, -30), (0.6, 0.1, 0)):
            with self.subTest(values=values), self.assertRaises(ValueError):
                cuts.check_settings(*values)


class CutListTests(unittest.TestCase):
    def test_rejects_unusable_documents(self):
        cases = [
            ([], "object"), (dict(document((0, 1)), version=True), "version"),
            (dict(document((0, 1)), extra=1), "unknown field"),
            (document((0, 1), duration=0), "source_duration"), (document(), "non-empty"),
            (document((2, 1)), "end after"), (document((-1, 1)), "non-negative"),
            (document((0, float("inf"))), "finite"), (document((0, True)), "finite"),
            (document((0, 3), (2, 4)), "overlaps"), (document((4, 5), (1, 2)), "precedes"),
            (document((0, 11)), "beyond"), (document((1, 1.001)), "one frame"),
            (document(*[(i, i + 0.5) for i in range(501)], duration=600), "too many"),
        ]
        for data, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                cuts.validate_cuts(data)

    def test_rejects_cuts_planned_for_another_video(self):
        with self.assertRaisesRegex(ValueError, "planned for"):
            cuts.validate_cuts(document((0, 1)), duration=12)

    def test_time_mapping(self):
        cut_list = cuts.validate_cuts(document((1, 3), (5, 6), (8, 10)))
        self.assertAlmostEqual(cut_list.duration, 5)
        for source, expected in ((0, 0), (1, 0), (2, 1), (3, 2), (4, 2), (5, 2), (5.5, 2.5),
                                 (7, 3), (9, 4), (10, 5), (11, 5)):
            self.assertAlmostEqual(cut_list.map_time(source), expected, msg=source)

    def test_adjacent_segments_merge(self):
        self.assertEqual(len(cuts.validate_cuts(document((0, 2), (2, 4))).frames), 1)

    def test_face_samples_in_removed_ranges_move_to_the_cut(self):
        cut_list = cuts.validate_cuts(document((1, 3), (5, 7)))
        samples = [{"time": t, "faces": [name]} for t, name in
                   ((0, "a"), (2, "b"), (3.5, "c"), (4.5, "d"), (6, "e"), (9, "f"))]
        retimed = [(round(item["time"], 6), item["faces"][0]) for item in cut_list.retime_samples(samples)]
        self.assertEqual(retimed, [(0, "a"), (1, "b"), (2, "d"), (3, "e")])

    def test_face_document_uses_cut_duration(self):
        cut_list = cuts.validate_cuts(document((4, 6)))
        with tempfile.TemporaryDirectory() as temp:
            boxes = Path(temp, "boxes.json")
            boxes.write_text(json.dumps({"version": 1, "coordinate_space": "normalized", "samples": [
                {"time": 0, "faces": [{"x": 0.4, "y": 0.2, "w": 0.2, "h": 0.2}]}]}), encoding="utf-8")
            meta = {"width": 1080, "height": 1920, "duration": 10.0}
            _, faces, _, _ = reel._resolve_framing(temp, "unused", meta, "center", boxes, None, cut_list)
        self.assertEqual(faces["duration"], 2)
        self.assertTrue(faces["summary"]["has_faces"])


class RetimeTests(TempCase):
    def setUp(self):
        super().setUp()
        self.cuts = self.write("cuts.json", document((0, 2), (4, 10)))

    def retime(self, name, content, output, **kwargs):
        path = self.root / output
        report = cuts.retime_transcript(self.cuts, self.write(name, content), path, **kwargs)
        loaded, findings = transcript_mod.load_transcript(path, duration=report["duration"])
        self.assertEqual(findings, [])
        return report, [(e["start"], e["end"], e["text"]) for e in loaded[loaded["kind"]]]

    def test_phrases_spanning_and_inside_cuts(self):
        report, entries = self.retime("in.txt", "0.5 - 5  Café first\n5 - 7  second\n", "out.txt")
        self.assertEqual(entries, [(0.5, 3, "Café first"), (3, 5, "second")])
        self.assertEqual(report["dropped"], [])

    def test_srt(self):
        source = ("1\n00:00:00,500 --> 00:00:01,500\nOne\n\n"
                  "2\n00:00:02,500 --> 00:00:03,500\nGone\n\n"
                  "3\n00:00:04,250 --> 00:00:06,000\nTwo\n")
        report, entries = self.retime("in.srt", source, "out.srt")
        self.assertEqual(entries, [(0.5, 1.5, "One"), (2.25, 4, "Two")])
        self.assertEqual(report["dropped"], [{"start": 2.5, "end": 3.5, "text": "Gone"}])

    def test_word_json(self):
        words = {"version": 1, "words": [{"text": "नमस्ते", "start": 1, "end": 1.5},
                                         {"text": "world", "start": 4.5, "end": 5}]}
        _, entries = self.retime("in.json", words, "out.json")
        self.assertEqual(entries, [(1, 1.5, "नमस्ते"), (2.5, 3, "world")])

    def test_outputs_are_protected(self):
        source = self.write("in.txt", "0.5 - 1  Hello\n")
        existing = self.write("out.txt", "mine")
        with self.assertRaisesRegex(FileExistsError, "--force"):
            cuts.retime_transcript(self.cuts, source, existing)
        self.assertEqual(existing.read_text(encoding="utf-8"), "mine")
        with self.assertRaisesRegex(ValueError, "input file"):
            cuts.retime_transcript(self.cuts, source, source, force=True)
        with patch.object(cuts.os, "replace", side_effect=OSError("simulated")), self.assertRaises(OSError):
            cuts.retime_transcript(self.cuts, source, existing, force=True)
        self.assertEqual(existing.read_text(encoding="utf-8"), "mine")
        self.assertEqual(sorted(p.name for p in self.root.iterdir()), ["cuts.json", "in.txt", "out.txt"])
        cuts.retime_transcript(self.cuts, source, existing, force=True)
        self.assertIn("Hello", existing.read_text(encoding="utf-8"))

    def test_invalid_transcripts_write_nothing(self):
        cases = (("0.5 - 1  Hi\n", "out.srt", "must end in .txt"),
                 ("3 - 1  Hi\n", "out.txt", "validation errors"),
                 ("2.5 - 3  Hi\n", "out.txt", "every transcript entry"))
        for content, output, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                cuts.retime_transcript(self.cuts, self.write("in.txt", content), self.root / output)
            self.assertFalse((self.root / output).exists())

    def test_cli_rejects_unrepresentable_cut_times_without_tracebacks(self):
        source = self.write("in.txt", "0 - 1  Fictional caption\n")
        output = self.write("out.txt", "existing transcript")
        cases = (
            document((0, 1), duration=10 ** 500),
            document((0, 1e308), duration=1e308),
            document((0, 10 ** 500)),
        )
        for data in cases:
            with self.subTest(duration=str(data["source_duration"])[:20]):
                self.cuts.write_text(json.dumps(data), encoding="utf-8")
                result = self.cli("cuts", "retime", self.cuts, source, output, "--force")
                self.assertEqual(result.returncode, 1)
                self.assertIn("finite", result.stderr)
                self.assertNotIn("Traceback", result.stderr)
                self.assertEqual(output.read_text(encoding="utf-8"), "existing transcript")

    def test_cli_needs_no_media_tools(self):
        source = self.write("in.txt", "4 - 5  Hello\n")
        result = self.cli("cuts", "retime", self.cuts, source, self.root / "out.txt", "--compact")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["entries"], 1)


@unittest.skipUnless(HAS_FFMPEG, "FFmpeg and FFprobe are required")
class MediaTests(TempCase):
    # Tone (with a white picture) everywhere except these silent, black ranges.
    SILENCES = ((0, 1), (2, 3.5), (4.5, 4.8), (6, 8), (9, 10))

    def clip(self, name="in.mp4", volume=0.5, silences=SILENCES, audio=True, rate=25):
        quiet = "+".join(f"between(t,{a},{b - 0.0001})" for a, b in silences) or "0"
        command = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                   f"color=white:s=180x320:r={rate}:d=10,drawbox=color=black:t=fill:enable='{quiet}'"]
        if audio:
            command += ["-f", "lavfi", "-i", f"aevalsrc='{volume}*sin(2*PI*440*t)*not({quiet})':s=44100:d=10"]
        path = self.root / name
        subprocess.run([*command, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", str(path)], check=True)
        return path

    def plan(self, video, *args):
        output = self.root / "cuts.json"
        result = self.cli("cuts", "plan", video, output, "--compact", *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return output, json.loads(result.stdout)

    def prepare(self, video, cuts_path):
        work = self.root / "work"
        with contextlib.redirect_stdout(io.StringIO()):
            reel.cmd_prep(video, work, quiet=True, cuts=cuts_path)
        return work, json.loads((work / "prep.json").read_text(encoding="utf-8"))

    def frames(self, video):
        """Return whether each output frame is white, and whether its audio is loud."""
        def decode(*args):
            return subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), *args, "-"],
                                  check=True, capture_output=True).stdout
        white = [value > 128 for value in decode("-vf", "scale=1:1,format=gray", "-f", "rawvideo")]
        audio = decode("-vn", "-ac", "1", "-ar", "48000", "-f", "s16le")
        samples = struct.unpack(f"<{len(audio) // 2}h", audio)
        return white, [max(map(abs, samples[i:i + 1600])) > 1000 for i in range(0, len(samples), 1600)]

    def test_cuts_stay_in_sync_across_segments(self):
        cuts_path, report = self.plan(self.clip())
        self.assertEqual(report["segments"], 3)
        work, prep = self.prepare(self.root / "in.mp4", cuts_path)
        # 1s + 1.5s(+0.3s short pause) + 1s of tone, plus 0.12s padding on six sides.
        self.assertAlmostEqual(prep["duration"], 5.22, delta=0.12)
        self.assertAlmostEqual(prep["duration"], prep["cuts"]["duration"], delta=0.06)
        self.assertEqual(prep["cuts"]["segments"], 3)
        probe = json.loads(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration",
             "-of", "json", str(work / "hf_app/assets/source.mp4")],
            check=True, capture_output=True, text=True).stdout)
        durations = {stream["codec_type"]: float(stream["duration"]) for stream in probe["streams"]}
        self.assertAlmostEqual(durations["audio"], durations["video"], delta=0.06)
        white, loud = self.frames(work / "hf_app/assets/source.mp4")
        self.assertAlmostEqual(len(white), len(loud), delta=2)
        edges = [[i for i in range(1, len(track)) if track[i] != track[i - 1]] for track in (white, loud)]
        self.assertEqual(len(edges[0]), 8)
        self.assertEqual(len(edges[1]), 8)
        for video_edge, audio_edge in zip(*edges):
            # The 25 fps source itself is only accurate to about one frame.
            self.assertLessEqual(abs(video_edge - audio_edge), 2, edges)

    def test_quiet_recordings_are_not_mistaken_for_silence(self):
        _, report = self.plan(self.clip(volume=0.01))
        self.assertEqual(report["segments"], 3)

    def test_many_segments_are_accepted_by_ffmpeg(self):
        keep = [(i * 0.08, i * 0.08 + 0.04) for i in range(cuts.MAX_SEGMENTS)]
        cut_list = cuts.validate_cuts(document(*keep, duration=40))
        self.assertEqual(len(cut_list.frames), cuts.MAX_SEGMENTS)
        source = self.root / "many-src.mp4"
        cut_wav = self.root / "many.wav"
        output = self.root / "many.mp4"
        subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=s=16x16:r=30:d=40",
             "-f", "lavfi", "-i", "sine=f=440:r=48000:d=40", "-c:v", "libx264", "-c:a", "aac",
             str(source)], check=True)
        reel.write_cut_audio(str(source), cut_list, str(cut_wav))
        result = subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(source), "-i", str(cut_wav),
             "-vf", cut_list.video_filter(), "-map", "0:v:0", "-map", "1:a:0", str(output)],
            capture_output=True, text=True)
        self.assertEqual((result.returncode, result.stderr), (0, ""))
        probe = json.loads(subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration",
             "-of", "json", str(output)],
            check=True, capture_output=True, text=True).stdout)
        durations = {stream["codec_type"]: float(stream["duration"]) for stream in probe["streams"]}
        self.assertAlmostEqual(durations["video"], 20, delta=0.12)
        self.assertAlmostEqual(durations["audio"], durations["video"], delta=0.06)

    def test_no_long_pause_keeps_whole_video(self):
        _, report = self.plan(self.clip(silences=()))
        self.assertEqual((report["segments"], report["removed_seconds"]), (1, 0))

    def test_silent_and_audio_free_videos_are_refused(self):
        for options, message in (({"volume": 0}, "No audio above"), ({"audio": False}, "no audio track")):
            with self.subTest(message=message):
                result = self.cli("cuts", "plan", self.clip(**options), self.root / "cuts.json")
                self.assertEqual(result.returncode, 1)
                self.assertIn(message, result.stderr)
                self.assertFalse((self.root / "cuts.json").exists())

    def test_handwritten_cuts_work_without_audio(self):
        video = self.clip(audio=False)
        _, prep = self.prepare(video, self.write("cuts.json", document((1, 2), (5, 6))))
        self.assertFalse(prep["has_audio"])
        self.assertAlmostEqual(prep["duration"], 2, delta=0.01)

    def test_auto_framing_uses_only_faces_on_the_cut_timeline(self):
        video = self.root / "wide.mp4"
        subprocess.run([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=640x360:r=30:d=5",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video),
        ], check=True)
        cuts_path = self.write("cuts.json", document((1, 2), (3, 4), duration=5))
        face = {"x": 0.12, "y": 0.22, "w": 0.12, "h": 0.2}
        center_crop = reel._center_crop_even(640, 360)
        for name, source_times, expected_times in (
            ("at-end", [4.0], []),
            ("after-end", [4.5], []),
            ("gap", [2.5, 3.5, 4.5], [1.0, 1.5]),
            ("no-opencv", None, []),
        ):
            with self.subTest(name=name):
                work = self.root / name
                boxes = None if source_times is None else self.write(f"{name}.json", {
                    "version": 1, "coordinate_space": "normalized",
                    "samples": [{"time": time, "faces": [face]} for time in source_times],
                })
                with patch.object(reel.framing_mod, "cv2_available", return_value=False), \
                        contextlib.redirect_stdout(io.StringIO()):
                    reel.cmd_prep(video, work, quiet=True, cuts=cuts_path,
                                  framing="auto", face_boxes=boxes)
                prep = json.loads((work / "prep.json").read_text(encoding="utf-8"))
                faces = json.loads((work / "faces.json").read_text(encoding="utf-8"))
                self.assertEqual(faces["duration"], prep["duration"])
                self.assertEqual(faces["duration"], 2.0)
                self.assertEqual([sample["time"] for sample in faces["samples"]], expected_times)
                self.assertEqual(faces["summary"]["has_faces"], bool(expected_times))
                framing = prep["framing"]
                self.assertEqual(framing["used_fallback"], not expected_times)
                if expected_times:
                    self.assertLess(framing["crop_window"]["x"], center_crop["x"])
                else:
                    self.assertEqual(framing["crop_window"], center_crop)
                if source_times is None:
                    self.assertTrue(any("OpenCV" in warning for warning in framing["warnings"]))
                audit, _ = reel.audit_mod.audit_project(work)
                self.assertTrue(audit["ok"], audit["findings"])
                self.assertEqual(audit["duration"], 2.0)
                self.assertEqual(audit["geometry"]["checked"], bool(expected_times))

    def test_cut_audio_temp_preserves_existing_work_files(self):
        video = self.clip()
        work = self.root / "work"
        work.mkdir()
        existing = work / "cut_audio_tmp.wav"
        existing.write_bytes(b"existing user audio")
        self.prepare(video, self.write("cuts.json", document((1, 2), (5, 6))))
        self.assertEqual(existing.read_bytes(), b"existing user audio")
        self.assertEqual(list(work.glob(".reel-cut-audio-*")), [])

    def test_invalid_cuts_do_not_create_a_project(self):
        video = self.clip()
        with self.assertRaisesRegex(ValueError, "planned for"):
            self.prepare(video, self.write("cuts.json", document((0, 1), duration=20)))
        self.assertFalse((self.root / "work").exists())

    def test_force_never_replaces_the_input_video(self):
        video = self.clip()
        original = video.read_bytes()
        result = self.cli("cuts", "plan", video, video, "--force")
        self.assertEqual(result.returncode, 1)
        self.assertIn("input file", result.stderr)
        self.assertEqual(video.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
