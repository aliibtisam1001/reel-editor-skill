import argparse
import glob
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import wave

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(SCRIPT_DIR)
RESOURCES_DIR = os.path.join(SKILL_ROOT, "resources")
HYPERFRAMES_VERSION = "0.10.65"


def get_skill_version():
    """Read the installed skill version from its package manifest."""
    manifest = Path(SKILL_ROOT) / "package.json"
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read skill version from {manifest}: {exc}") from None

    version = data.get("version") if isinstance(data, dict) else None
    if not isinstance(version, str) or not re.fullmatch(
        r"\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?", version
    ):
        raise ValueError(f"Invalid or missing version in {manifest}")

    return version


if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import audit as audit_mod
import compiler as compiler_mod
import cuts as cuts_mod
import framing as framing_mod
import plan_model


def validate_bundle():
    """Fail before encoding if a copied/installed skill is incomplete."""
    required = [
        "hyperframes.json", "reel.css", "lib/gsap.min.js", "lib/GSAP-LICENSE.txt",
        "fonts/anton.woff2", "fonts/instrument-serif-italic.woff2", "fonts/inter-tight.woff2",
        "fonts/Anton-OFL.txt", "fonts/InstrumentSerif-OFL.txt", "fonts/InterTight-OFL.txt",
        "THIRD_PARTY_NOTICES.md", "template/index.html", "template/assets/example-card.svg",
        "template/compositions/ch1-hook.html", "template/compositions/ch2-list.html",
        "template/compositions/ch3-close.html", "template/compositions/captions.html",
        "stickers/sticker-grad.svg", "stickers/sticker-cash.svg",
        "stickers/sticker-bolt.svg", "stickers/sticker-star.svg",
        "edit-plan.schema.json",
    ]
    missing = [p for p in required if not os.path.isfile(os.path.join(RESOURCES_DIR, p))]
    for rel in (
        "LICENSE", "references/edit-plan.md", "references/face-framing.md",
        "references/silence-cuts.md",
        "scripts/reel.py", "scripts/plan_model.py", "scripts/transcript.py",
        "scripts/compiler.py", "scripts/audit.py", "scripts/html_parse.py",
        "scripts/framing.py", "scripts/cuts.py",
    ):
        if not os.path.isfile(os.path.join(SKILL_ROOT, rel)):
            missing.append(rel)
    if missing:
        raise FileNotFoundError("Incomplete skill bundle: " + ", ".join(missing))


def stage_template(hf_app, duration=12, demo=False, has_audio=False):
    copy_resources(hf_app)
    template = Path(RESOURCES_DIR) / "template"
    html = (template / "index.html").read_text(encoding="utf-8")
    if demo:
        for name in ("compositions", "assets"):
            shutil.copytree(template / name, Path(hf_app) / name, dirs_exist_ok=True)
    else:
        html = re.sub(r"<!-- DEMO START -->.*?<!-- DEMO END -->", "<!-- Add authored chapter and caption hosts here. -->", html, flags=re.S)
        media = (f'<video id="main-video" class="clip" src="assets/source.mp4" data-start="0" '
                 f'data-duration="{duration}" data-has-audio="{str(has_audio).lower()}" '
                 'data-track-index="0" playsinline' + ("" if has_audio else " muted") + '></video>')
        html = re.sub(r"<!-- FOOTAGE START -->.*?<!-- FOOTAGE END -->", media, html, flags=re.S)
        # The agent adds emphasis cues after inspecting speech; demo cues may
        # extend beyond a short input and should not enter the footage starter.
        html = re.sub(r"<script>.*?</script>", '<script>const tl=gsap.timeline({paused:true});window.__timelines=window.__timelines||{};window.__timelines.main=tl;</script>', html, flags=re.S)
    html = html.replace('data-duration="12"', f'data-duration="{duration}"', 1)
    (Path(hf_app) / "index.html").write_text(html, encoding="utf-8")


def cmd_sample(work_dir):
    hf_app = Path(work_dir).expanduser().resolve() / "hf_app"
    if hf_app.exists() and any(hf_app.iterdir()):
        raise FileExistsError(f"Use a new work directory; project already exists: {hf_app}")
    stage_template(hf_app, demo=True)
    print(json.dumps({"hf_app": str(hf_app), "duration": 12, "note": "Silent vector demo; no personal footage or speech."}, indent=2))


def cmd_doctor():
    tools = {name: shutil.which(name) for name in ("node", "ffmpeg", "ffprobe")}
    node_version = run_cmd(["node", "--version"]).stdout.strip() if tools["node"] else None
    node_ok = bool(node_version) and tuple(map(int, node_version.lstrip("v").split(".")[:3])) >= (22, 19, 0)
    try:
        validate_bundle()
        bundle_error = None
    except FileNotFoundError as exc:
        bundle_error = str(exc)
    try:
        cli = find_hyperframes_mjs()
    except FileNotFoundError:
        cli = None
    ok = bool(all(tools.values()) and node_ok and cli and not bundle_error)
    script = os.path.abspath(__file__)
    setup_hint = f'python "{script}" setup'
    doctor_hint = f'python "{script}" doctor'
    next_steps = []
    if not tools["node"]:
        next_steps.append(
            "Install Node.js 22.19 or newer with npm, reopen the terminal, then run: "
            + setup_hint
        )
    elif not node_ok:
        next_steps.append(
            f"Upgrade Node.js to 22.19 or newer (found {node_version or 'unknown version'}), "
            "reopen the terminal, then run: " + doctor_hint
        )
    for tool in ("ffmpeg", "ffprobe"):
        if not tools[tool]:
            next_steps.append(
                f"Install {tool} and add it to PATH, then rerun: " + doctor_hint
            )
    if not cli:
        next_steps.append("Install the pinned HyperFrames CLI with: " + setup_hint)
    if bundle_error:
        next_steps.append(
            "Restore the missing skill files or reinstall the complete skill folder, then rerun: "
            + doctor_hint
        )
    print(json.dumps({"ok": ok, "python": sys.version.split()[0], "node_version": node_version,
                      "node_supported": node_ok, "tools": tools, "hyperframes": cli,
                      "optional": {"opencv": framing_mod.cv2_available()},
                      "bundle_error": bundle_error, "next_steps": next_steps,
                      "note": "Browser, optional OpenCV face detection, and speech models are checked when used."}, indent=2))
    return 0 if ok else 1


def cmd_setup():
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise FileNotFoundError("Install Node.js >=22.19 with npm, then run setup again.")
    proc = run_cmd([npm, "install", "--prefix", SKILL_ROOT, "--no-audit", "--no-fund"])
    if proc.stderr:
        print(proc.stderr, file=sys.stderr)
    return cmd_doctor()


class ProgressReporter:
    """Flush stage/elapsed updates to stderr while blocking tools run."""

    def __init__(self, label, quiet=False, interval=10.0):
        if interval <= 0:
            raise ValueError("Progress interval must be positive.")
        self.label = label
        self.quiet = quiet
        self.interval = interval
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = None
        self._stage = label

    def __enter__(self):
        self._started = time.monotonic()
        self.stage(f"{self.label} started")
        if not self.quiet:
            self._thread = threading.Thread(target=self._heartbeat, daemon=True)
            self._thread.start()
        return self

    def _write(self, message):
        elapsed = time.monotonic() - self._started
        print(f"[reel] {message} ({elapsed:.0f}s elapsed)", file=sys.stderr, flush=True)

    def stage(self, message):
        with self._lock:
            self._stage = message
            if not self.quiet:
                self._write(message)

    def _heartbeat(self):
        while not self._stop.wait(self.interval):
            with self._lock:
                if not self._stop.is_set():
                    self._write(f"{self._stage}; still running")

    def __exit__(self, exc_type, exc_value, traceback):
        self._stop.set()
        if self._thread is not None:
            self._thread.join()
        if not self.quiet:
            outcome = "complete" if exc_type is None else (
                "interrupted" if issubclass(exc_type, KeyboardInterrupt) else "failed"
            )
            self._write(f"{self.label} {outcome}")


def run_cmd(cmd, cwd=None, check=True, env=None):
    merged_env = os.environ.copy()
    merged_env["HYPERFRAMES_NO_TELEMETRY"] = "1"
    if env:
        merged_env.update(env)
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        env=merged_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({proc.returncode}): {' '.join(cmd)}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def find_hyperframes_mjs(cwd=None):
    candidates = []

    # 1. Local node_modules walking up from cwd and from skill root
    for anchor in filter(None, [SKILL_ROOT, cwd, os.getcwd()]):
        cur = os.path.abspath(anchor)
        for _ in range(6):
            candidates.append(
                os.path.join(cur, "node_modules", "hyperframes", "bin", "hyperframes.mjs")
            )
            parent = os.path.dirname(cur)
            if parent == cur:
                break
            cur = parent

    # 2. Global npm installations (Windows APPDATA, POSIX npm prefixes)
    if os.environ.get("APPDATA"):
        candidates.append(
            os.path.join(os.environ["APPDATA"], "npm", "node_modules", "hyperframes", "bin", "hyperframes.mjs")
        )
    candidates.extend([
        "/usr/local/lib/node_modules/hyperframes/bin/hyperframes.mjs",
        "/usr/lib/node_modules/hyperframes/bin/hyperframes.mjs",
        os.path.expanduser("~/.npm-global/lib/node_modules/hyperframes/bin/hyperframes.mjs"),
    ])

    # 3. Cached npx installation
    cache_roots = [os.path.expanduser("~/.npm/_npx")]
    if os.environ.get("LOCALAPPDATA"):
        cache_roots.insert(0, os.path.join(os.environ["LOCALAPPDATA"], "npm-cache", "_npx"))
    for cache_root in cache_roots:
        candidates.extend(sorted(glob.glob(os.path.join(cache_root, "*", "node_modules", "hyperframes", "bin", "hyperframes.mjs"))))

    launcher = shutil.which("hyperframes")
    if launcher:
        resolved = Path(launcher).resolve()
        candidates.extend([str(resolved), str(resolved.parent / "node_modules/hyperframes/bin/hyperframes.mjs")])

    for path in candidates:
        if path and path.endswith(".mjs") and os.path.isfile(path):
            manifest = Path(path).parent.parent / "package.json"
            try:
                if json.loads(manifest.read_text(encoding="utf-8"))["version"] == HYPERFRAMES_VERSION:
                    return path
            except (OSError, ValueError, KeyError):
                continue

    raise FileNotFoundError(
        f"Hyperframes {HYPERFRAMES_VERSION} not found. Run: python \"{os.path.abspath(__file__)}\" setup"
    )


def probe_media(path):
    proc = run_cmd([
        "ffprobe", "-v", "quiet", "-print_format", "json",
        "-show_format", "-show_streams", path
    ])
    data = json.loads(proc.stdout)
    streams = data.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not v_stream:
        raise RuntimeError(f"No video stream found in {path}")
    duration = float(data.get("format", {}).get("duration") or v_stream.get("duration") or 0)
    if duration <= 0 or not math.isfinite(duration):
        raise ValueError("Input must have a finite, positive duration.")
    transfer = v_stream.get("color_transfer", "")
    primaries = v_stream.get("color_primaries", "")
    is_hdr = transfer in ("arib-std-b67", "smpte2084") or primaries == "bt2020"
    return {
        "duration": round(duration, 6),
        "width": int(v_stream.get("width", 0)),
        "height": int(v_stream.get("height", 0)),
        "r_frame_rate": v_stream.get("r_frame_rate", ""),
        "has_audio": a_stream is not None,
        "is_hdr": is_hdr,
        "color_transfer": transfer,
        "color_primaries": primaries,
    }


def write_cut_audio(source, cut_list, wav_path):
    """Write a 48 kHz stereo WAV that keeps the same frames as the video cuts.

    PCM is sliced in process so a long keep list never has to fit on the
    Windows command line, and so FFmpeg 8.0's no-op aselect cannot leave the
    soundtrack uncut.
    """
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", source, "-vn", "-map", "0:a:0",
         "-af", cuts_mod.ALIGN_AUDIO, "-ac", "2", "-ar", str(cuts_mod.SAMPLE_RATE),
         "-f", "s16le", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip() or "ffmpeg failed"
        raise RuntimeError(f"Could not decode audio for cuts: {detail}")
    frame_bytes = cuts_mod.SAMPLES_PER_FRAME * 2 * 2
    pcm = b"".join(proc.stdout[first * frame_bytes:last * frame_bytes]
                   for first, last in cut_list.frames)
    if not pcm:
        raise RuntimeError("Cutting removed all audio samples.")
    with wave.open(wav_path, "wb") as writer:
        writer.setnchannels(2)
        writer.setsampwidth(2)
        writer.setframerate(cuts_mod.SAMPLE_RATE)
        writer.writeframes(pcm)


def normalization_filter(source, prefix=""):
    # Match the renderer's stereo output before measuring loudness. Otherwise
    # duplicating a normalized mono channel into stereo changes integrated LUFS.
    # An optional prefix (such as cuts) is measured and returned with the filter.
    stereo = (prefix + "," if prefix else "") + "aformat=channel_layouts=stereo"
    target = stereo + ",loudnorm=I=-14:TP=-1.5:LRA=11"
    measured = run_cmd([
        "ffmpeg", "-hide_banner", "-i", source, "-vn", "-map", "0:a:0",
        "-af", target + ":print_format=json", "-f", "null", "-",
    ])
    start = measured.stderr.rfind("{")
    if start < 0:
        raise RuntimeError("FFmpeg did not return a loudness analysis.")
    data, _ = json.JSONDecoder().raw_decode(measured.stderr[start:])
    fields = {"measured_I": "input_i", "measured_TP": "input_tp",
              "measured_LRA": "input_lra", "measured_thresh": "input_thresh",
              "offset": "target_offset"}
    if not all(math.isfinite(float(data[key])) for key in fields.values()):
        # A track containing digital silence cannot be brought to -14 LUFS.
        return stereo
    params = ":".join(f"{dest}={data[key]}" for dest, key in fields.items())
    return target + ":" + params + ":linear=true"


def copy_resources(hf_app_dir):
    validate_bundle()
    assets_dir = os.path.join(hf_app_dir, "assets")
    fonts_dir = os.path.join(assets_dir, "fonts")
    lib_dir = os.path.join(hf_app_dir, "lib")
    comp_dir = os.path.join(hf_app_dir, "compositions")
    for d in (assets_dir, fonts_dir, lib_dir, comp_dir):
        os.makedirs(d, exist_ok=True)

    shutil.copy2(os.path.join(SKILL_ROOT, "LICENSE"), os.path.join(hf_app_dir, "LICENSE"))
    shutil.copy2(os.path.join(RESOURCES_DIR, "reel.css"), os.path.join(assets_dir, "reel.css"))
    shutil.copy2(os.path.join(RESOURCES_DIR, "THIRD_PARTY_NOTICES.md"), os.path.join(hf_app_dir, "THIRD_PARTY_NOTICES.md"))

    hf_json_src = os.path.join(RESOURCES_DIR, "hyperframes.json")
    if os.path.isfile(hf_json_src):
        shutil.copy2(hf_json_src, os.path.join(hf_app_dir, "hyperframes.json"))

    res_fonts = os.path.join(RESOURCES_DIR, "fonts")
    if os.path.isdir(res_fonts):
        for f in os.listdir(res_fonts):
            shutil.copy2(os.path.join(res_fonts, f), os.path.join(fonts_dir, f))

    res_lib = os.path.join(RESOURCES_DIR, "lib")
    if os.path.isdir(res_lib):
        for f in os.listdir(res_lib):
            shutil.copy2(os.path.join(res_lib, f), os.path.join(lib_dir, f))

    res_stickers = os.path.join(RESOURCES_DIR, "stickers")
    if os.path.isdir(res_stickers):
        for f in os.listdir(res_stickers):
            shutil.copy2(os.path.join(res_stickers, f), os.path.join(assets_dir, f))


def build_speech_timeline(source_mp4, work_dir):
    audio_mp3 = os.path.join(work_dir, "audio.mp3")
    audio_wav = os.path.join(work_dir, "audio_tmp.wav")
    timeline_txt = os.path.join(work_dir, "speech_timeline.txt")

    run_cmd(["ffmpeg", "-y", "-i", source_mp4, "-vn", "-c:a", "libmp3lame", "-q:a", "2", audio_mp3])
    run_cmd(["ffmpeg", "-y", "-i", source_mp4, "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", audio_wav])

    sil_proc = run_cmd(
        ["ffmpeg", "-i", audio_mp3, "-af", "silencedetect=noise=-30dB:d=0.15", "-f", "null", "-"],
        check=False,
    )
    silence_lines = [
        line.strip()
        for line in (sil_proc.stderr or "").splitlines()
        if "silence_" in line
    ]

    bars = []
    with wave.open(audio_wav, "rb") as w:
        sr = w.getframerate()
        step = max(1, int(sr * 0.1))
        t = 0
        while raw := w.readframes(step):
            chunk = struct.unpack("<" + str(len(raw) // 2) + "h", raw)
            rms = math.sqrt(sum(x * x for x in chunk) / len(chunk))
            bars.append(f"{t / 10:5.1f}s: " + "#" * min(30, int(rms / 150)))
            t += 1

    try:
        os.remove(audio_wav)
    except OSError:
        pass

    with open(timeline_txt, "w", encoding="utf-8") as f:
        f.write("Silence and energy only; this is NOT a transcript.\n\n")
        f.write("=== SILENCE DETECT (-30dB, >=0.15s) ===\n")
        f.write("\n".join(silence_lines) + "\n\n")
        f.write("=== 100ms SPEECH ENERGY ===\n")
        f.write("\n".join(bars) + "\n")

    return audio_mp3, timeline_txt, silence_lines


def emit_report(report, report_path, compact=False, compact_report=None):
    """Keep complete diagnostics on disk; optionally print only their summary."""
    report_path = Path(report_path).resolve()
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if compact:
        output = dict(compact_report)
        output["report_path"] = str(report_path)
        print(json.dumps(output, separators=(",", ":")))
    else:
        print(json.dumps(report, indent=2))


def _center_crop_even(width, height):
    base = framing_mod.center_crop_window(width, height)
    return framing_mod._even_window(base["x"], base["y"], base["w"], base["h"], width, height)


def _resolve_framing(work_abs, raw_abs, meta, mode, face_boxes, face_fps, cut_list=None):
    """Validate supplied boxes or optionally detect faces, and plan the crop."""
    width, height = int(meta["width"]), int(meta["height"])
    if width <= 0 or height <= 0:
        raise ValueError("Input video has invalid dimensions.")
    warnings = []
    samples_source = None
    detector = "supplied"
    if face_boxes:
        doc = framing_mod.load_face_boxes(face_boxes, duration=meta["duration"])
        samples_source = framing_mod.normalized_to_source(doc, width, height)
    elif mode == "auto":
        face_fps = 1.0 if face_fps is None else float(face_fps)
        framing_mod.detection_times(meta["duration"], face_fps)  # validate early
        if not framing_mod.cv2_available():
            warnings.append(
                "Automatic framing needs optional OpenCV; install opencv-python-headless or pass "
                "--face-boxes. Falling back to the center crop."
            )
            detector = "unavailable"
        else:
            try:
                normalized, detector, detect_warnings = framing_mod.detect_faces_in_video(
                    raw_abs, fps=face_fps, duration=meta["duration"], work_parent=work_abs
                )
                warnings.extend(detect_warnings)
                samples_source = framing_mod.normalized_to_source(
                    {"samples": normalized}, width, height
                )
            except Exception as exc:
                warnings.append(
                    f"Automatic face detection failed ({exc}); falling back to the center crop."
                )
                detector = "unavailable"
    elif face_fps is not None:
        framing_mod.detection_times(meta["duration"], float(face_fps))

    duration = meta["duration"]
    if cut_list is not None:
        duration = cut_list.duration
        if samples_source is not None:
            samples_source = cut_list.retime_samples(samples_source)

    used_fallback = False
    envelope = None
    if mode == "auto":
        if samples_source is not None:
            result = framing_mod.compute_auto_crop(width, height, samples_source)
            crop = result["crop"]
            used_fallback = bool(result["used_fallback"])
            warnings.extend(result["warnings"])
            envelope = result.get("envelope")
        else:
            crop = _center_crop_even(width, height)
            used_fallback = True
    else:
        crop = _center_crop_even(width, height)

    faces_doc = None
    if mode == "auto" or samples_source is not None:
        samples_canvas = []
        if samples_source is not None:
            samples_canvas = framing_mod.source_to_canvas(samples_source, width, height, crop)
        faces_doc = framing_mod.build_faces_document(
            samples_canvas, detector=detector, fallback=used_fallback,
            duration=duration, warnings=warnings,
        )
    return crop, faces_doc, warnings, detected_details(detector, used_fallback, envelope)


def detected_details(detector, used_fallback, envelope=None):
    return {"detector": detector, "used_fallback": bool(used_fallback), "subject_envelope": envelope}


def cmd_prep(raw_video, work_dir, compact=False, quiet=False,
             framing="center", face_boxes=None, face_fps=None, cuts=None):
    with ProgressReporter("Preparation", quiet=quiet) as progress:
        _prepare(raw_video, work_dir, compact, progress,
                 framing=framing, face_boxes=face_boxes, face_fps=face_fps, cuts=cuts)


def _prepare(raw_video, work_dir, compact, progress, framing="center", face_boxes=None, face_fps=None,
             cuts=None):
    raw_abs = os.path.abspath(raw_video)
    if not os.path.isfile(raw_abs):
        raise FileNotFoundError(f"Raw video not found: {raw_abs}")

    work_abs = os.path.abspath(work_dir)
    hf_app = os.path.join(work_abs, "hf_app")
    if os.path.isdir(hf_app) and os.listdir(hf_app):
        raise FileExistsError(f"Use a new work directory; project already exists: {hf_app}")
    cut_list = None
    if cuts:
        # Reject unusable cuts before creating a project that would block a retry.
        cut_list = cuts_mod.load_cuts(cuts, duration=probe_media(raw_abs)["duration"])
    frames_dir = os.path.join(work_abs, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    progress.stage("Staging local assets")
    copy_resources(hf_app)

    progress.stage("Inspecting input video")
    meta = probe_media(raw_abs)
    source_mp4 = os.path.join(hf_app, "assets", "source.mp4")
    if framing not in ("center", "auto"):
        raise ValueError("Framing mode must be 'center' or 'auto'.")

    progress.stage("Resolving smart framing")
    crop, faces_doc, framing_warnings, framing_details = _resolve_framing(
        work_abs, raw_abs, meta, framing, face_boxes, face_fps, cut_list
    )
    faces_json = None
    if faces_doc is not None:
        faces_json = os.path.join(work_abs, "faces.json")
        framing_mod.write_json_atomic(faces_json, faces_doc)

    progress.stage("Normalizing footage and audio")
    vf_parts = [cut_list.video_filter()] if cut_list else []
    if meta["is_hdr"]:
        vf_parts.extend([
            "zscale=t=linear:npl=100",
            "format=gbrpf32le",
            "zscale=p=bt709",
            "tonemap=tonemap=hable:desat=0",
            "zscale=t=bt709:m=bt709:r=tv",
        ])
    if framing == "auto":
        vf_parts.extend([
            f"crop={crop['w']}:{crop['h']}:{crop['x']}:{crop['y']}",
            "scale=1080:1920", "setsar=1", "format=yuv420p",
        ])
    else:
        vf_parts.extend(["scale=1080:1920:force_original_aspect_ratio=increase", "crop=1080:1920", "setsar=1", "format=yuv420p"])

    cut_wav = None
    try:
        ffmpeg_cmd = ["ffmpeg", "-y", "-i", raw_abs]
        audio_source = raw_abs
        if cut_list and meta["has_audio"]:
            with tempfile.NamedTemporaryFile(
                dir=work_abs, prefix=".reel-cut-audio-", suffix=".wav", delete=False
            ) as staged_audio:
                cut_wav = staged_audio.name
            write_cut_audio(raw_abs, cut_list, cut_wav)
            audio_source = cut_wav
            ffmpeg_cmd.extend(["-i", cut_wav, "-map", "0:v:0", "-map", "1:a:0"])
        else:
            ffmpeg_cmd.extend(["-map", "0:v:0", "-map", "0:a:0?"])
        ffmpeg_cmd.extend([
            "-vf", ",".join(vf_parts),
            "-r", "30",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-g", "30",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart",
        ])
        if meta["has_audio"]:
            ffmpeg_cmd.extend(["-af", normalization_filter(audio_source), "-ac", "2", "-ar", "48000", "-c:a", "aac", "-b:a", "192k"])
        else:
            ffmpeg_cmd.append("-an")
        ffmpeg_cmd.append(source_mp4)
        run_cmd(ffmpeg_cmd)
    finally:
        if cut_wav and os.path.isfile(cut_wav):
            os.remove(cut_wav)

    norm_meta = probe_media(source_mp4)
    duration = norm_meta["duration"]
    stage_template(hf_app, duration, has_audio=norm_meta["has_audio"])
    starter_index_sha256 = hashlib.sha256(
        Path(hf_app, "index.html").read_bytes()
    ).hexdigest()

    progress.stage("Extracting inspection images")
    grid_fps = 20.0 / duration
    grid_png = os.path.join(frames_dir, "grid.png")
    run_cmd([
        "ffmpeg", "-y", "-i", source_mp4,
        "-vf", f"fps={grid_fps},scale=270:480,tile=5x4",
        "-frames:v", "1", "-update", "1", grid_png
    ])

    measure_t = min(5.0, duration / 2.0)
    measure_png = os.path.join(frames_dir, "measure_grid.png")
    run_cmd([
        "ffmpeg", "-y", "-ss", str(measure_t), "-i", source_mp4,
        "-frames:v", "1", "-update", "1",
        "-vf", "drawgrid=width=100:height=100:thickness=2:color=red@0.5",
        measure_png
    ])

    audio_mp3 = None
    if not os.path.isfile(grid_png) or not os.path.isfile(measure_png):
        raise RuntimeError("Frame extraction did not produce the inspection images.")
    timeline_txt = None
    silence_count = 0
    if norm_meta["has_audio"]:
        progress.stage("Preparing speech inspection audio")
        audio_mp3, timeline_txt, silence_lines = build_speech_timeline(source_mp4, work_abs)
        silence_count = len(silence_lines)

    progress.stage("Writing preparation report")
    faces_summary = (faces_doc or {}).get("summary") or {}
    framing_report = {
        "mode": framing,
        "crop_window": crop,
        "source_width": meta["width"],
        "source_height": meta["height"],
        "faces_json": faces_json,
        "has_faces": bool(faces_summary.get("has_faces", False)),
        "safe_zoom_max": faces_summary.get("safe_zoom_max"),
        "safe_zoom_unrounded": faces_summary.get("safe_zoom_unrounded"),
        "subject_outside_frame_at_rest": faces_summary.get("subject_outside_frame_at_rest"),
        "detector": framing_details["detector"],
        "used_fallback": framing_details["used_fallback"],
        "subject_envelope": framing_details["subject_envelope"],
        "warnings": framing_warnings,
    }
    summary = {
        "raw_video": raw_abs,
        "work_dir": work_abs,
        "hf_app": hf_app,
        "source_mp4": source_mp4,
        "duration": duration,
        "is_hdr_source": meta["is_hdr"],
        "has_audio": norm_meta["has_audio"],
        "audio_mp3": audio_mp3,
        "speech_timeline_txt": timeline_txt,
        "silence_events": silence_count,
        "grid_png": grid_png,
        "measure_grid_png": measure_png,
        "framing": framing_report,
        "faces_json": faces_json,
        "starter_index_sha256": starter_index_sha256,
        "cuts": dict(cut_list.summary(), keep=cut_list.segments) if cut_list else None,
        "next": "Author chapters and accurate timed captions; the starter currently contains footage only.",
    }
    brief = {key: summary[key] for key in (
        "hf_app", "duration", "has_audio", "grid_png", "measure_grid_png",
        "audio_mp3", "speech_timeline_txt",
    )}
    if cut_list:
        brief["cuts"] = cut_list.summary()
    emit_report(summary, Path(work_abs, "prep.json"), compact, brief)


def cmd_faces(work_dir, face_boxes=None, face_fps=1.0, compact=False):
    work_abs = os.path.abspath(work_dir)
    prep_path = Path(work_abs, "prep.json")
    if not prep_path.is_file():
        raise FileNotFoundError(f"prep.json not found: {prep_path}")
    prep = json.loads(prep_path.read_text(encoding="utf-8"))
    duration = prep.get("duration")
    if not framing_mod.is_number(duration) or duration <= 0:
        raise ValueError("prep.json has no finite positive duration.")
    framing_mod.detection_times(duration, float(face_fps))
    warnings = []
    detector = "supplied"
    fallback = False
    if face_boxes:
        doc = framing_mod.load_face_boxes(face_boxes, duration=duration)
        # The faces command treats supplied boxes as coordinates in the sampled
        # 1080x1920 image space (the normalized source video).
        samples_source = framing_mod.normalized_to_source(doc, 1080.0, 1920.0)
    else:
        if not framing_mod.cv2_available():
            raise RuntimeError(
                "Automatic face detection needs optional OpenCV (opencv-python-headless). "
                "Install it or pass --face-boxes."
            )
        source = os.path.join(work_abs, "hf_app", "assets", "source.mp4")
        if not os.path.isfile(source):
            raise FileNotFoundError(f"Normalized source video not found: {source}")
        normalized, detector, detect_warnings = framing_mod.detect_faces_in_video(
            source, fps=float(face_fps), duration=duration, work_parent=work_abs
        )
        warnings.extend(detect_warnings)
        samples_source = framing_mod.normalized_to_source(
            {"samples": normalized}, 1080.0, 1920.0
        )
    samples_canvas = framing_mod.source_to_canvas(samples_source, 1080.0, 1920.0, None)
    faces_doc = framing_mod.build_faces_document(
        samples_canvas, detector=detector, fallback=fallback,
        duration=duration, warnings=warnings,
    )
    faces_path = Path(work_abs, "faces.json")
    framing_mod.write_json_atomic(faces_path, faces_doc)
    report = {
        "ok": True,
        "faces_json": str(faces_path),
        "summary": faces_doc["summary"],
        "warnings": warnings,
    }
    if compact:
        print(json.dumps({"ok": True, "faces_json": str(faces_path),
                          "summary": faces_doc["summary"], "warning_count": len(warnings)},
                         separators=(",", ":")))
    else:
        print(json.dumps(report, indent=2))
    return report


def cmd_plan_init(work_dir, transcript=None, force=False, compact=False):
    info = plan_model.plan_init(work_dir, transcript_path=transcript, force=force)
    if compact:
        info = {key: info[key] for key in ("plan_path", "duration", "chapters", "captions", "zooms")}
    print(json.dumps(info, indent=2))
    return info


def cmd_plan_export_srt(work_dir, output, force=False, compact=False):
    info = plan_model.plan_export_srt(work_dir, output, force=force)
    print(json.dumps(info, separators=(",", ":")) if compact else json.dumps(info, indent=2))
    return info


def cmd_cuts_plan(raw_video, output, min_silence=cuts_mod.DEFAULT_MIN_SILENCE,
                  padding=cuts_mod.DEFAULT_PADDING, noise_db=cuts_mod.DEFAULT_NOISE_DB,
                  force=False, compact=False):
    cuts_mod.check_settings(min_silence, padding, noise_db)
    raw_abs = os.path.abspath(raw_video)
    if not os.path.isfile(raw_abs):
        raise FileNotFoundError(f"Raw video not found: {raw_abs}")
    output = cuts_mod.check_output(output, (raw_abs,), force=force)
    meta = probe_media(raw_abs)
    if not meta["has_audio"]:
        raise ValueError("The video has no audio track, so silences cannot be detected.")
    # Detect after the same loudness normalization as prep; otherwise quiet
    # recordings would be mistaken for silence.
    proc = run_cmd([
        "ffmpeg", "-hide_banner", "-nostats", "-i", raw_abs, "-vn", "-map", "0:a:0",
        "-af", normalization_filter(raw_abs, cuts_mod.ALIGN_AUDIO)
        + f",silencedetect=noise={noise_db}dB:d={min_silence}", "-f", "null", "-",
    ])
    silences = cuts_mod.parse_silences(proc.stderr, meta["duration"])
    document = cuts_mod.propose_cuts(silences, meta["duration"], min_silence, padding, noise_db)
    cut_list = cuts_mod.validate_cuts(document)
    cuts_mod.write_output(output, json.dumps(document, indent=2) + "\n", force=force)
    report = {"cuts_path": str(output), **cut_list.summary()}
    if not compact:
        report["keep"] = document["keep"]
        report["next"] = "Review keep segments, then run prep with --cuts. Retime an existing transcript with cuts retime."
    print(json.dumps(report, separators=(",", ":")) if compact else json.dumps(report, indent=2))
    return report


def cmd_cuts_retime(cuts, transcript, output, force=False, compact=False):
    report = cuts_mod.retime_transcript(cuts, transcript, output, force=force)
    print(json.dumps(report, separators=(",", ":")) if compact else json.dumps(report, indent=2))
    return report


def cmd_compile(work_dir, force=False, compact=False):
    report, report_path = compiler_mod.compile_project(work_dir, force=force)
    if compact:
        output = compiler_mod.compact_compile_report(report, report_path)
        print(json.dumps(output, separators=(",", ":")))
    else:
        print(json.dumps(report, indent=2))
    return report


def cmd_audit(work_dir, transcript=None, compact=False):
    report, report_path = audit_mod.audit_project(work_dir, transcript_path=transcript)
    Path(work_dir).expanduser().resolve().mkdir(parents=True, exist_ok=True)
    if compact:
        output = audit_mod.compact_audit_report(report, report_path)
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(output, separators=(",", ":")))
    else:
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(json.dumps(report, indent=2))
    if not report["ok"]:
        sys.exit(1)
    return report


def hf_command(args, cwd):
    cli = find_hyperframes_mjs(cwd)
    if cli.endswith(".mjs"):
        return ["node", cli] + args
    return [cli] + args


def cmd_verify(work_dir, times_csv=None, compact=False):
    hf_app = os.path.join(os.path.abspath(work_dir), "hf_app")
    html = Path(hf_app, "index.html").read_text(encoding="utf-8")
    duration = float(re.search(r'data-duration=[\"\']([0-9.]+)', html)[1])
    times = [float(x) for x in times_csv.split(",")] if times_csv else [min(0.2, duration / 2), duration / 2, max(0, duration - 0.1)]
    if any(not math.isfinite(t) or t < 0 or t >= duration for t in times):
        raise ValueError(f"Snapshot times must be finite seconds in [0, {duration}).")
    times_csv = ",".join(str(t) for t in sorted(set(times)))
    check_proc = run_cmd(hf_command(["check", "--json"], hf_app), cwd=hf_app, check=False)

    raw_out = check_proc.stdout
    json_start = raw_out.find("{")
    if json_start == -1:
        raise RuntimeError(f"hyperframes check did not emit JSON:\n{raw_out}\n{check_proc.stderr}")

    report, _ = json.JSONDecoder().raw_decode(raw_out[json_start:])
    Path(work_dir, "check-report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lint_err = report.get("lint", {}).get("errorCount", 0)
    runtime_err = report.get("runtime", {}).get("errorCount", 0)
    layout_err = report.get("layout", {}).get("errorCount", 0)
    contrast_ok = report.get("contrast", {})
    craft_findings = report.get("craft", {}).get("findings", [])
    non_safe_layout = [
        f for f in report.get("layout", {}).get("findings", [])
        if f.get("code") != "outside_safe_zone"
    ]

    snap_dir = os.path.join(hf_app, "snapshots")
    snap_proc = run_cmd(
        hf_command(["snapshot", "--at", times_csv, "-o", "snapshots"], hf_app),
        cwd=hf_app,
        check=True,
    )
    contact_sheets = sorted(glob.glob(os.path.join(snap_dir, "contact-sheet*.jpg")))

    try:
        audit_report, _ = audit_mod.audit_project(work_dir)
        geometry = audit_report.get("geometry") or {
            "checked": False, "source": "none", "errors": 0, "warnings": 0, "findings": [],
        }
    except Exception as exc:  # geometry must not hide the browser check report
        geometry = {"checked": False, "source": "none", "errors": 0, "warnings": 0,
                    "findings": [audit_mod.finding("geometry_audit_failed",
                                                    f"Geometry audit could not run: {exc}",
                                                    severity="warning")]}
    result = {
        "check_ok": report.get("ok", False),
        "errors": {"lint": lint_err, "runtime": runtime_err, "layout": layout_err},
        "contrast": {"checked": contrast_ok.get("checked"), "passed": contrast_ok.get("passed"), "warnings": contrast_ok.get("warningCount")},
        "craft_findings": craft_findings,
        "non_safe_zone_layout_findings": non_safe_layout,
        "all_findings": {k: v.get("findings", []) for k, v in report.items() if isinstance(v, dict) and v.get("findings")},
        "geometry": geometry,
        "contact_sheets": contact_sheets,
        "snapshot_stdout": snap_proc.stdout.strip().splitlines()[-8:],
    }
    geometry_failed = bool(geometry.get("checked") and geometry.get("errors", 0))
    failed = bool(check_proc.returncode or report.get("browserSkipped", False)
                  or not report.get("ok", False) or lint_err or runtime_err or layout_err
                  or geometry_failed)
    brief = {
        "ok": not failed,
        "errors": result["errors"],
        "browser_skipped": bool(report.get("browserSkipped", False)),
        "contrast": result["contrast"],
        "finding_counts": {key: len(value) for key, value in result["all_findings"].items()},
        "geometry": audit_mod.compact_geometry(geometry),
        "contact_sheets": contact_sheets,
        "visual_review_required": True,
    }
    emit_report(result, Path(work_dir, "verify-report.json"), compact, brief)
    if failed:
        sys.exit(1)


def cmd_render(work_dir, output_mp4, compact=False, quiet=False):
    with ProgressReporter("Render", quiet=quiet) as progress:
        _render(work_dir, output_mp4, compact, progress)


def _render(work_dir, output_mp4, compact, progress):
    hf_app = os.path.join(os.path.abspath(work_dir), "hf_app")
    out_abs = os.path.abspath(output_mp4)
    if Path(out_abs).suffix.lower() != ".mp4":
        raise ValueError("Output must end in .mp4.")
    if os.path.exists(out_abs):
        raise FileExistsError(f"Output exists; choose a new filename: {out_abs}")
    os.makedirs(os.path.dirname(out_abs), exist_ok=True)

    progress.stage("Rendering video (including browser setup)")
    run_cmd(
        hf_command(["render", "--fps", "30", "--quality", "high", "--output", out_abs], hf_app),
        cwd=hf_app,
        check=True,
    )

    progress.stage("Checking rendered video")
    meta = probe_media(out_abs)
    lufs_line = None
    measured_lufs = None
    if meta["has_audio"]:
        progress.stage("Measuring rendered loudness")
        eb = run_cmd(
            ["ffmpeg", "-i", out_abs, "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
            check=False,
        )
        for line in (eb.stderr or "").splitlines():
            if line.strip().startswith("I:") and "LUFS" in line:
                lufs_line = line.strip()
        if eb.returncode:
            raise RuntimeError("FFmpeg failed to measure rendered loudness.")
        if lufs_line:
            match = re.search(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", lufs_line)
            measured_lufs = float(match[1]) if match else None

    result = {
        "output_mp4": out_abs,
        "size_mb": round(os.path.getsize(out_abs) / (1024 * 1024), 2),
        "width": meta["width"],
        "height": meta["height"],
        "fps": meta["r_frame_rate"],
        "duration": meta["duration"],
        "measured_loudness": lufs_line,
        "loudness_within_1_lu": abs(measured_lufs + 14) <= 1 if measured_lufs is not None else None,
    }
    dimensions_ok = meta["width"] == 1080 and meta["height"] == 1920 and meta["r_frame_rate"] == "30/1"
    loudness_failed = result["loudness_within_1_lu"] is False and measured_lufs > -60
    brief = {key: result[key] for key in (
        "output_mp4", "width", "height", "fps", "duration",
        "measured_loudness", "loudness_within_1_lu",
    )}
    brief["ok"] = dimensions_ok and not loudness_failed
    progress.stage("Writing render report")
    emit_report(result, Path(work_dir, "render-report.json"), compact, brief)
    if not dimensions_ok:
        raise RuntimeError("Rendered output does not match 1080x1920 at 30 fps; see render-report.json.")
    if loudness_failed:
        raise RuntimeError("Rendered loudness differs from -14 LUFS by more than 1 LU; see render-report.json.")



def main(argv=None):
    parser = argparse.ArgumentParser(description="Prepare, check, and render portable vertical reels.")
    parser.add_argument("--version", action="store_true",
                        help="Show the installed reel-editor version and exit.")
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("doctor", help="Check prerequisites and the installed skill.")
    commands.add_parser("setup", help="Install the pinned local Hyperframes CLI.")
    sample = commands.add_parser("sample", help="Create the silent demonstration.")
    sample.add_argument("work_dir")
    prep = commands.add_parser("prep", help="Prepare footage in a new work directory.")
    prep.add_argument("raw_video")
    prep.add_argument("work_dir")
    prep.add_argument("--framing", choices=("center", "auto"), default="center",
                      help="Static 9:16 crop: center (default) or face-aware auto.")
    prep.add_argument("--face-boxes", help="Face-boxes JSON for framing/geometry (prep source coordinates).")
    prep.add_argument("--face-fps", type=float, default=None,
                      help="Sampling rate for optional OpenCV face detection (max 10).")
    prep.add_argument("--cuts", help="Cuts JSON from `cuts plan`; only its keep segments are prepared.")
    cuts = commands.add_parser("cuts", help="Plan silence cuts or retime a transcript to match them.")
    cuts_commands = cuts.add_subparsers(dest="cuts_command", required=True)
    cuts_plan = cuts_commands.add_parser("plan", help="Propose segments to keep, without changing the video.")
    cuts_plan.add_argument("raw_video")
    cuts_plan.add_argument("cuts_json")
    cuts_plan.add_argument("--min-silence", type=float, default=cuts_mod.DEFAULT_MIN_SILENCE,
                           help="Shortest silence to cut, in seconds (default %(default)s).")
    cuts_plan.add_argument("--padding", type=float, default=cuts_mod.DEFAULT_PADDING,
                           help="Silence kept next to speech, in seconds (default %(default)s).")
    cuts_plan.add_argument("--noise-db", type=float, default=cuts_mod.DEFAULT_NOISE_DB,
                           help="Silence threshold after loudness normalization (default %(default)s).")
    cuts_retime = cuts_commands.add_parser("retime", help="Shift a timed transcript to the cut timeline.")
    cuts_retime.add_argument("cuts_json")
    cuts_retime.add_argument("transcript")
    cuts_retime.add_argument("output")
    for command in (cuts_plan, cuts_retime):
        command.add_argument("--force", action="store_true", help="Overwrite an existing output file.")
        command.add_argument("--compact", action="store_true", help="Print concise JSON.")
    faces = commands.add_parser("faces", help="Write faces.json from boxes or optional OpenCV detection.")
    faces.add_argument("work_dir")
    faces.add_argument("--face-boxes", help="Face-boxes JSON in normalized 1080x1920 sampled-image space.")
    faces.add_argument("--face-fps", type=float, default=1.0, help="Sampling rate for optional OpenCV detection (max 10).")
    faces.add_argument("--compact", action="store_true", help="Print concise JSON.")
    plan = commands.add_parser("plan", help="Initialize or export an edit plan.")
    plan_commands = plan.add_subparsers(dest="plan_command", required=True)
    plan_init = plan_commands.add_parser("init", help="Create edit-plan.json from prep.json.")
    plan_init.add_argument("work_dir")
    plan_init.add_argument("--transcript", help="Optional timed transcript (.txt, plain .srt or word-level .json).")
    plan_init.add_argument("--force", action="store_true", help="Overwrite an existing edit-plan.json.")
    plan_init.add_argument("--compact", action="store_true", help="Print concise JSON.")
    export_srt = plan_commands.add_parser("export-srt", help="Export edit-plan captions as plain-text SRT.")
    export_srt.add_argument("work_dir")
    export_srt.add_argument("output_srt")
    export_srt.add_argument("--force", action="store_true", help="Overwrite an existing subtitle file.")
    export_srt.add_argument("--compact", action="store_true", help="Print concise JSON.")
    compile_cmd = commands.add_parser("compile", help="Compile edit-plan.json into HyperFrames HTML.")
    compile_cmd.add_argument("work_dir")
    compile_cmd.add_argument("--force", action="store_true", help="Replace generated files even if edited.")
    compile_cmd.add_argument("--compact", action="store_true", help="Print concise JSON.")
    audit_cmd = commands.add_parser("audit", help="Semantically audit the plan/HTML and geometry.")
    audit_cmd.add_argument("work_dir")
    audit_cmd.add_argument("--transcript", help="Optional timed transcript (.txt, plain .srt or word-level .json).")
    audit_cmd.add_argument("--compact", action="store_true", help="Print concise JSON.")
    verify = commands.add_parser("verify", help="Run all checks and capture selected frames.")
    verify.add_argument("work_dir")
    verify.add_argument("times", nargs="?", help="Comma-separated snapshot times in seconds.")
    render = commands.add_parser("render", help="Render a new MP4 and check output metadata.")
    render.add_argument("work_dir")
    render.add_argument("output_mp4")
    for command in (prep, verify, render):
        command.add_argument("--compact", action="store_true",
                             help="Print concise JSON; retain the complete report on disk.")
    # plan init, faces, compile, and audit define their own --compact above.
    for command in (prep, render):
        command.add_argument("--quiet", action="store_true",
                             help="Suppress stage/elapsed progress on stderr; keep errors and reports.")
    argv = sys.argv[1:] if argv is None else argv
    args = parser.parse_args(argv)

    if args.version:
        print(f"reel-editor {get_skill_version()}")
        return

    if args.command is None:
        parser.print_help()
        return

    if args.command == "doctor":
        sys.exit(cmd_doctor())
    if args.command == "setup":
        sys.exit(cmd_setup())
    if args.command == "sample":
        cmd_sample(args.work_dir)
    elif args.command == "prep":
        cmd_prep(args.raw_video, args.work_dir, compact=args.compact, quiet=args.quiet,
                 framing=args.framing, face_boxes=args.face_boxes, face_fps=args.face_fps,
                 cuts=args.cuts)
    elif args.command == "cuts":
        if args.cuts_command == "plan":
            cmd_cuts_plan(args.raw_video, args.cuts_json, min_silence=args.min_silence,
                          padding=args.padding, noise_db=args.noise_db, force=args.force,
                          compact=args.compact)
        elif args.cuts_command == "retime":
            cmd_cuts_retime(args.cuts_json, args.transcript, args.output, force=args.force,
                            compact=args.compact)
    elif args.command == "faces":
        cmd_faces(args.work_dir, face_boxes=args.face_boxes, face_fps=args.face_fps,
                  compact=args.compact)
    elif args.command == "plan":
        if args.plan_command == "init":
            cmd_plan_init(args.work_dir, transcript=args.transcript, force=args.force,
                          compact=args.compact)
        elif args.plan_command == "export-srt":
            cmd_plan_export_srt(args.work_dir, args.output_srt, force=args.force, compact=args.compact)
    elif args.command == "compile":
        cmd_compile(args.work_dir, force=args.force, compact=args.compact)
    elif args.command == "audit":
        cmd_audit(args.work_dir, transcript=args.transcript, compact=args.compact)
    elif args.command == "verify":
        cmd_verify(args.work_dir, args.times, compact=args.compact)
    elif args.command == "render":
        cmd_render(args.work_dir, args.output_mp4, compact=args.compact, quiet=args.quiet)



if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"reel: {exc}", file=sys.stderr)
        sys.exit(1)
