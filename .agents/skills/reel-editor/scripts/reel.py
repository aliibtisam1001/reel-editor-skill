import glob
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import wave

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_ROOT = os.path.dirname(SCRIPT_DIR)
RESOURCES_DIR = os.path.join(SKILL_ROOT, "resources")
HYPERFRAMES_VERSION = "0.10.65"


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
    ]
    missing = [p for p in required if not os.path.isfile(os.path.join(RESOURCES_DIR, p))]
    if not os.path.isfile(os.path.join(SKILL_ROOT, "LICENSE")):
        missing.append("LICENSE (beside SKILL.md)")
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
                      "bundle_error": bundle_error, "next_steps": next_steps,
                      "note": "Browser and optional speech models are checked when used."}, indent=2))
    return 0 if ok else 1


def cmd_setup():
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not npm:
        raise FileNotFoundError("Install Node.js >=22.19 with npm, then run setup again.")
    proc = run_cmd([npm, "install", "--prefix", SKILL_ROOT, "--no-audit", "--no-fund"])
    if proc.stderr:
        print(proc.stderr, file=sys.stderr)
    return cmd_doctor()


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


def normalization_filter(source):
    # Match the renderer's stereo output before measuring loudness. Otherwise
    # duplicating a normalized mono channel into stereo changes integrated LUFS.
    target = "aformat=channel_layouts=stereo,loudnorm=I=-14:TP=-1.5:LRA=11"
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
        return "aformat=channel_layouts=stereo"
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


def cmd_prep(raw_video, work_dir):
    raw_abs = os.path.abspath(raw_video)
    if not os.path.isfile(raw_abs):
        raise FileNotFoundError(f"Raw video not found: {raw_abs}")

    work_abs = os.path.abspath(work_dir)
    hf_app = os.path.join(work_abs, "hf_app")
    if os.path.isdir(hf_app) and os.listdir(hf_app):
        raise FileExistsError(f"Use a new work directory; project already exists: {hf_app}")
    frames_dir = os.path.join(work_abs, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    copy_resources(hf_app)

    meta = probe_media(raw_abs)
    source_mp4 = os.path.join(hf_app, "assets", "source.mp4")

    vf_parts = []
    if meta["is_hdr"]:
        vf_parts.extend([
            "zscale=t=linear:npl=100",
            "format=gbrpf32le",
            "zscale=p=bt709",
            "tonemap=tonemap=hable:desat=0",
            "zscale=t=bt709:m=bt709:r=tv",
        ])
    vf_parts.extend(["scale=1080:1920:force_original_aspect_ratio=increase", "crop=1080:1920", "setsar=1", "format=yuv420p"])

    ffmpeg_cmd = [
        "ffmpeg", "-y", "-i", raw_abs,
        "-map", "0:v:0", "-map", "0:a:0?",
        "-vf", ",".join(vf_parts),
        "-r", "30",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-g", "30",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-movflags", "+faststart",
    ]
    if meta["has_audio"]:
        ffmpeg_cmd.extend(["-af", normalization_filter(raw_abs), "-ac", "2", "-ar", "48000", "-c:a", "aac", "-b:a", "192k"])
    else:
        ffmpeg_cmd.append("-an")
    ffmpeg_cmd.append(source_mp4)
    run_cmd(ffmpeg_cmd)

    norm_meta = probe_media(source_mp4)
    duration = norm_meta["duration"]
    stage_template(hf_app, duration, has_audio=norm_meta["has_audio"])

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
        audio_mp3, timeline_txt, silence_lines = build_speech_timeline(source_mp4, work_abs)
        silence_count = len(silence_lines)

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
        "next": "Author chapters and accurate timed captions; the starter currently contains footage only.",
    }
    with open(os.path.join(work_abs, "prep.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


def hf_command(args, cwd):
    cli = find_hyperframes_mjs(cwd)
    if cli.endswith(".mjs"):
        return ["node", cli] + args
    return [cli] + args


def cmd_verify(work_dir, times_csv=None):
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

    result = {
        "check_ok": report.get("ok", False),
        "errors": {"lint": lint_err, "runtime": runtime_err, "layout": layout_err},
        "contrast": {"checked": contrast_ok.get("checked"), "passed": contrast_ok.get("passed"), "warnings": contrast_ok.get("warningCount")},
        "craft_findings": craft_findings,
        "non_safe_zone_layout_findings": non_safe_layout,
        "all_findings": {k: v.get("findings", []) for k, v in report.items() if isinstance(v, dict) and v.get("findings")},
        "contact_sheets": contact_sheets,
        "snapshot_stdout": snap_proc.stdout.strip().splitlines()[-8:],
    }
    print(json.dumps(result, indent=2))
    if check_proc.returncode or report.get("browserSkipped", False) or not report.get("ok", False) or lint_err or runtime_err or layout_err:
        sys.exit(1)


def cmd_render(work_dir, output_mp4):
    hf_app = os.path.join(os.path.abspath(work_dir), "hf_app")
    out_abs = os.path.abspath(output_mp4)
    if Path(out_abs).suffix.lower() != ".mp4":
        raise ValueError("Output must end in .mp4.")
    if os.path.exists(out_abs):
        raise FileExistsError(f"Output exists; choose a new filename: {out_abs}")
    os.makedirs(os.path.dirname(out_abs), exist_ok=True)

    run_cmd(
        hf_command(["render", "--fps", "30", "--quality", "high", "--output", out_abs], hf_app),
        cwd=hf_app,
        check=True,
    )

    meta = probe_media(out_abs)
    lufs_line = None
    measured_lufs = None
    if meta["has_audio"]:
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
    Path(work_dir, "render-report.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    if meta["width"] != 1080 or meta["height"] != 1920 or meta["r_frame_rate"] != "30/1":
        raise RuntimeError("Rendered output does not match 1080x1920 at 30 fps; see render-report.json.")
    if result["loudness_within_1_lu"] is False and measured_lufs > -60:
        raise RuntimeError("Rendered loudness differs from -14 LUFS by more than 1 LU; see render-report.json.")


def main():
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        print("Usage: reel.py doctor | setup | sample <work_dir> | prep <video> <work_dir> | verify <work_dir> [times] | render <work_dir> <output.mp4>")
        return
    sub = sys.argv[1]
    if sub == "doctor":
        sys.exit(cmd_doctor())
    if sub == "setup":
        sys.exit(cmd_setup())
    if len(sys.argv) < 3:
        print(f"Missing arguments for {sub}; run --help.", file=sys.stderr)
        sys.exit(2)
    if sub == "sample":
        cmd_sample(sys.argv[2])
    elif sub == "prep":
        if len(sys.argv) < 4:
            print("Usage: reel.py prep <raw_video_path> <work_dir>", file=sys.stderr)
            sys.exit(2)
        cmd_prep(sys.argv[2], sys.argv[3])
    elif sub == "verify":
        times = sys.argv[3] if len(sys.argv) >= 4 else None
        cmd_verify(sys.argv[2], times)
    elif sub == "render":
        if len(sys.argv) < 4:
            print("Usage: reel.py render <work_dir> <output_mp4>", file=sys.stderr)
            sys.exit(2)
        cmd_render(sys.argv[2], sys.argv[3])
    else:
        print(f"Unknown subcommand: {sub}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    try:
        main()
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"reel: {exc}", file=sys.stderr)
        sys.exit(1)
