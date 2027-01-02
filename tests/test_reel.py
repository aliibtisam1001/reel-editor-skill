"""Regression checks for copying the skill and preparing project starters."""

import contextlib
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
from urllib.parse import quote
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".agents/skills/reel-editor"
spec = importlib.util.spec_from_file_location("reel", SKILL / "scripts/reel.py")
reel = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reel)
package_spec = importlib.util.spec_from_file_location("package_skill", ROOT / "scripts/package_skill.py")
package_skill = importlib.util.module_from_spec(package_spec)
package_spec.loader.exec_module(package_skill)


class PortableSkillTests(unittest.TestCase):
    def test_version_cli_reads_installed_skill_manifest(self):
        result = subprocess.run(
            [sys.executable, str(SKILL / "scripts/reel.py"), "--version"],
            cwd=ROOT,
            env={**os.environ, "PATH": ""},
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0)
        version = json.loads((SKILL / "package.json").read_text(encoding="utf-8"))["version"]
        self.assertEqual(result.stdout.strip(), f"reel-editor {version}")
        self.assertEqual(result.stderr, "")

    def test_version_cli_uses_copied_skill_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            copied_skill = Path(temp) / "standalone-skill"
            shutil.copytree(SKILL, copied_skill,
                            ignore=shutil.ignore_patterns("node_modules", "__pycache__", ".hyperframes", ".git"))

            manifest = copied_skill / "package.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["version"] = "9.8.7"
            manifest.write_text(json.dumps(data), encoding="utf-8")

            result = subprocess.run(
                [sys.executable, str(copied_skill / "scripts/reel.py"), "--version"],
                cwd=temp,
                env={**os.environ, "PATH": ""},
                capture_output=True,
                text=True,
            )

            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout.strip(), "reel-editor 9.8.7")
            self.assertEqual(result.stderr, "")

    def test_version_cli_rejects_invalid_manifest_version(self):
        with tempfile.TemporaryDirectory() as temp:
            copied_skill = Path(temp) / "standalone-skill"
            shutil.copytree(SKILL, copied_skill,
                            ignore=shutil.ignore_patterns("node_modules", "__pycache__", ".hyperframes", ".git"))

            manifest = copied_skill / "package.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["version"] = "invalid"
            manifest.write_text(json.dumps(data), encoding="utf-8")

            result = subprocess.run(
                [sys.executable, str(copied_skill / "scripts/reel.py"), "--version"],
                cwd=temp,
                env={**os.environ, "PATH": ""},
                capture_output=True,
                text=True,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Invalid or missing version", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_version_cli_rejects_missing_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            copied_skill = Path(temp) / "standalone-skill"
            shutil.copytree(SKILL, copied_skill,
                            ignore=shutil.ignore_patterns("node_modules", "__pycache__", ".hyperframes", ".git"))
            (copied_skill / "package.json").unlink()

            result = subprocess.run(
                [sys.executable, str(copied_skill / "scripts/reel.py"), "--version"],
                cwd=temp,
                env={**os.environ, "PATH": ""},
                capture_output=True,
                text=True,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Cannot read skill version", result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_version_cli_rejects_malformed_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            copied_skill = Path(temp) / "standalone-skill"
            shutil.copytree(SKILL, copied_skill,
                            ignore=shutil.ignore_patterns("node_modules", "__pycache__", ".hyperframes", ".git"))
            (copied_skill / "package.json").write_text(
                "{invalid json",
                encoding="utf-8",
            )

            result = subprocess.run(
                [sys.executable, str(copied_skill / "scripts/reel.py"), "--version"],
                cwd=temp,
                env={**os.environ, "PATH": ""},
                capture_output=True,
                text=True,
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Cannot read skill version", result.stderr)
            self.assertNotIn("Traceback", result.stderr)


    def doctor(self, *, present=("node", "ffmpeg", "ffprobe"), node_version="v22.19.0",
               cli="/opt/hyperframes/bin/hyperframes.mjs", bundle_error=None):
        tools = {name: f"/usr/bin/{name}" if name in present else None
                 for name in ("node", "ffmpeg", "ffprobe")}

        def validate():
            if bundle_error:
                raise FileNotFoundError(bundle_error)

        def find_cli():
            if cli is None:
                raise FileNotFoundError("Hyperframes not found")
            return cli

        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(reel.shutil, "which", side_effect=lambda name: tools.get(name)))
            if tools["node"]:
                stack.enter_context(patch.object(
                    reel, "run_cmd", return_value=SimpleNamespace(stdout=node_version + "\n")
                ))
            stack.enter_context(patch.object(reel, "validate_bundle", side_effect=validate))
            stack.enter_context(patch.object(reel, "find_hyperframes_mjs", side_effect=find_cli))
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = reel.cmd_doctor()
        return code, json.loads(output.getvalue())

    def test_doctor_reports_no_next_steps_when_ready(self):
        code, report = self.doctor()
        self.assertEqual(code, 0)
        self.assertTrue(report["ok"])
        self.assertEqual(report["next_steps"], [])

    def test_doctor_next_steps_quote_an_installed_path_with_spaces(self):
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "Skill Dir/scripts/reel.py"
            with patch.object(reel, "__file__", str(script)):
                code, report = self.doctor(present=("ffmpeg", "ffprobe"))
            self.assertEqual(code, 1)
            self.assertFalse(report["ok"])
            self.assertEqual(len(report["next_steps"]), 1)
            self.assertIn("Node.js 22.19", report["next_steps"][0])
            self.assertIn(f'python "{script}" setup', report["next_steps"][0])

    def test_doctor_next_steps_for_unsupported_node(self):
        code, report = self.doctor(node_version="v20.18.0")
        self.assertEqual(code, 1)
        self.assertFalse(report["node_supported"])
        self.assertTrue(any("Upgrade Node.js to 22.19 or newer" in step and "v20.18.0" in step
                            for step in report["next_steps"]))
        self.assertTrue(any('" doctor' in step for step in report["next_steps"]))

    def test_doctor_next_steps_for_missing_ffmpeg_and_ffprobe(self):
        code, report = self.doctor(present=("node",))
        self.assertEqual(code, 1)
        steps = "\n".join(report["next_steps"])
        self.assertIn("Install ffmpeg and add it to PATH", steps)
        self.assertIn("Install ffprobe and add it to PATH", steps)
        self.assertNotIn("Node.js", steps)

    def test_doctor_next_steps_for_missing_hyperframes_cli(self):
        code, report = self.doctor(cli=None)
        self.assertEqual(code, 1)
        self.assertIsNone(report["hyperframes"])
        self.assertTrue(any("pinned HyperFrames CLI" in step and '" setup' in step
                            for step in report["next_steps"]))

    def test_doctor_next_steps_for_incomplete_bundle(self):
        code, report = self.doctor(bundle_error="Incomplete skill bundle: missing.png")
        self.assertEqual(code, 1)
        self.assertEqual(report["bundle_error"], "Incomplete skill bundle: missing.png")
        self.assertTrue(any("Restore the missing skill files" in step and '" doctor' in step
                            for step in report["next_steps"]))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg/FFprobe not installed")
    def test_mono_audio_stays_near_target_when_prepared_as_stereo(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "mono.wav"
            output = Path(temp) / "stereo.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "anoisesrc=color=pink:amplitude=0.2:sample_rate=48000:seed=42",
                            "-t", "4", "-ac", "1", str(source)], check=True, capture_output=True)
            audio_filter = reel.normalization_filter(str(source))
            subprocess.run(["ffmpeg", "-v", "error", "-i", str(source), "-af", audio_filter,
                            "-ac", "2", "-ar", "48000", str(output)], check=True, capture_output=True)
            metadata = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams",
                                                  "-of", "json", str(output)], check=True,
                                                 capture_output=True, text=True).stdout)
            self.assertEqual(metadata["streams"][0]["channels"], 2)
            measured = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(output), "-af",
                                       "ebur128=framelog=quiet", "-f", "null", "-"],
                                      check=True, capture_output=True, text=True)
            values = reel.re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", measured.stderr)
            self.assertTrue(values)
            self.assertLessEqual(abs(float(values[-1]) + 14), 1)

    def test_copied_skill_generates_complete_sample_without_repository(self):
        with tempfile.TemporaryDirectory() as temp:
            installed = Path(temp) / "unrelated-agent/skills/reel-editor"
            shutil.copytree(SKILL, installed, ignore=shutil.ignore_patterns("node_modules", "__pycache__"))
            project = Path(temp) / "workspace/demo/hf_app"
            with patch.object(reel, "RESOURCES_DIR", str(installed / "resources")):
                reel.stage_template(project, demo=True)
            for name in ("index.html", "LICENSE", "hyperframes.json", "lib/gsap.min.js",
                         "assets/fonts/anton.woff2", "assets/fonts/Anton-OFL.txt",
                         "assets/example-card.svg", "compositions/captions.html"):
                self.assertTrue((project / name).is_file(), name)
            for html in project.rglob("*.html"):
                text = html.read_text(encoding="utf-8")
                self.assertNotIn(str(installed), text)
                self.assertNotIn("fonts.googleapis.com", text)

    def test_footage_starter_uses_real_duration_and_omits_fictional_captions(self):
        with tempfile.TemporaryDirectory() as temp:
            project = Path(temp) / "hf_app"
            reel.stage_template(project, duration=0.3, has_audio=False)
            html = (project / "index.html").read_text(encoding="utf-8")
            self.assertIn('data-duration="0.3"', html)
            self.assertIn('data-has-audio="false"', html)
            self.assertIn(" muted", html)
            self.assertIn('src="assets/source.mp4"', html)
            self.assertNotIn('data-composition-src=', html)
            self.assertNotIn("demo-backdrop\" data-layout-ignore", html)
            self.assertFalse((project / "compositions/captions.html").exists())

    def test_source_audio_is_preserved_in_starter(self):
        with tempfile.TemporaryDirectory() as temp:
            reel.stage_template(temp, duration=3.5, has_audio=True)
            html = Path(temp, "index.html").read_text(encoding="utf-8")
            self.assertIn('data-has-audio="true"', html)
            self.assertNotIn(" muted", html)

    def test_missing_bundle_fails_before_copy(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(reel, "RESOURCES_DIR", temp):
                with self.assertRaisesRegex(FileNotFoundError, "Incomplete skill bundle"):
                    reel.copy_resources(Path(temp) / "output")
            self.assertFalse(Path(temp, "output").exists())

    def test_installed_pinned_cli_is_preferred_and_wrong_version_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp) / "skill"
            cli = base / "node_modules/hyperframes/bin/hyperframes.mjs"
            cli.parent.mkdir(parents=True)
            cli.write_text("", encoding="utf-8")
            manifest = cli.parent.parent / "package.json"
            manifest.write_text(json.dumps({"version": "0.10.65"}), encoding="utf-8")
            real_isfile = reel.os.path.isfile
            with patch.object(reel, "SKILL_ROOT", str(base)), patch.object(reel.os.path, "isfile", side_effect=lambda p: str(p) == str(cli) and real_isfile(p)):
                self.assertEqual(Path(reel.find_hyperframes_mjs()), cli)
                manifest.write_text(json.dumps({"version": "0.0.1"}), encoding="utf-8")
                with self.assertRaises(FileNotFoundError):
                    reel.find_hyperframes_mjs()

    def test_sample_does_not_overwrite_existing_project(self):
        with tempfile.TemporaryDirectory() as temp:
            with contextlib.redirect_stdout(io.StringIO()):
                reel.cmd_sample(temp)
            marker = Path(temp, "hf_app/index.html")
            marker.write_text("user edit", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                reel.cmd_sample(temp)
            self.assertEqual(marker.read_text(encoding="utf-8"), "user edit")

    def test_example_source_matches_bundled_template(self):
        for source in (SKILL / "resources/template").rglob("*"):
            if source.is_file():
                relative = source.relative_to(SKILL / "resources/template")
                self.assertEqual(source.read_bytes(), (ROOT / "examples/sample-reel" / relative).read_bytes(), str(relative))

    def test_release_archive_runs_as_an_independent_installed_skill(self):
        with tempfile.TemporaryDirectory() as temp:
            archive_path = package_skill.build_archive(SKILL, Path(temp) / "skill.zip")
            extracted = Path(temp) / "agent-skills"
            with zipfile.ZipFile(archive_path) as archive:
                names = archive.namelist()
                self.assertIn("reel-editor/LICENSE", names)
                self.assertIn("reel-editor/resources/fonts/Anton-OFL.txt", names)
                self.assertFalse(any("node_modules" in n or "__pycache__" in n or ".hyperframes" in n for n in names))
                self.assertFalse(any(Path(n).suffix.lower() in (".mp4", ".mov", ".wav", ".mp3") for n in names))
                archive.extractall(extracted)
            standalone = extracted / "reel-editor"
            guide = standalone / "references/edit-plan.md"
            example = "../resources/examples/minimal-edit-plan.json"
            self.assertIn(f"]({example})", guide.read_text(encoding="utf-8"))
            self.assertTrue((guide.parent / example).is_file())
            work = Path(temp) / "separate-workspace/demo"
            proc = subprocess.run([sys.executable, str(standalone / "scripts/reel.py"), "sample", str(work)],
                                  cwd=temp, check=True, capture_output=True, text=True)
            result = json.loads(proc.stdout)
            # Windows runners can use an 8.3 alias for the same temp directory.
            self.assertTrue(Path(result["hf_app"]).samefile(work / "hf_app"))
            self.assertEqual((work / "hf_app/LICENSE").read_bytes(), (standalone / "LICENSE").read_bytes())
            self.assertTrue((work / "hf_app/compositions/ch1-hook.html").is_file())

    def test_release_archive_supports_paths_with_spaces_and_unicode(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            archive_path = package_skill.build_archive(SKILL, base / "skill.zip")
            installed = base / "Agent Skills é 日本"
            with zipfile.ZipFile(archive_path) as archive:
                archive.extractall(installed)
            standalone = installed / "reel-editor"
            work = base / "My Wörkspace 動画" / "demo reel"
            unrelated = base / "unrelated"
            unrelated.mkdir()

            proc = subprocess.run([sys.executable, str(standalone / "scripts/reel.py"), "sample", str(work)],
                                  cwd=unrelated, check=True, capture_output=True, text=True, encoding="utf-8")
            project = work / "hf_app"
            # Compare filesystem identity: Windows can spell one path several ways.
            self.assertTrue(Path(json.loads(proc.stdout)["hf_app"]).samefile(project))
            self.assertEqual(list(unrelated.iterdir()), [])

            for name in ("index.html", "LICENSE", "THIRD_PARTY_NOTICES.md", "hyperframes.json",
                         "lib/gsap.min.js", "assets/reel.css", "assets/example-card.svg",
                         "assets/fonts/anton.woff2", "assets/fonts/instrument-serif-italic.woff2",
                         "assets/fonts/inter-tight.woff2", "compositions/captions.html",
                         "compositions/ch1-hook.html", "compositions/ch2-list.html",
                         "compositions/ch3-close.html"):
                self.assertTrue((project / name).is_file(), name)

            # Generated HTML must not depend on the install, workspace, or repository
            # location, including slash-separated and percent-encoded spellings.
            forbidden = {"file://"}
            for location in (installed, work, ROOT):
                for path in (location, location.resolve()):
                    forbidden.update((str(path), path.as_posix(), quote(path.as_posix(), safe="/:")))
            pages = list(project.rglob("*.html"))
            self.assertTrue(pages)
            for page in pages:
                text = page.read_text(encoding="utf-8")
                for value in forbidden:
                    self.assertNotIn(value, text, page.name)

    def test_release_archives_are_reproducible(self):
        with tempfile.TemporaryDirectory() as temp:
            first = package_skill.build_archive(SKILL, Path(temp) / "first.zip")
            second = package_skill.build_archive(SKILL, Path(temp) / "second.zip")
            self.assertEqual(first.read_bytes(), second.read_bytes())


if __name__ == "__main__":
    unittest.main()
