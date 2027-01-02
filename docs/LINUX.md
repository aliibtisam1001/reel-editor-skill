# Ubuntu setup

This page documents the `apt` setup for Ubuntu and the exact environment in which the standalone CLI was tested. The test was a **local, CLI-only** run on a physical Ubuntu laptop (not a VM, container, or cloud runner) using only the synthetic silent sample. Coding-agent discovery, speech editing, and optional OpenCV face detection were not tested.

## Install prerequisites with apt

Ubuntu 26.04 LTS provides compatible versions of the required tools in its default archive. Open a terminal and run:

```sh
sudo apt update
sudo apt install -y python3 nodejs npm ffmpeg
```

Open a new terminal and verify the tools and their paths:

```sh
python3 --version
node --version
npm --version
ffmpeg -version
ffprobe -version
command -v python3 node npm ffmpeg ffprobe
```

Python must be 3.10 or newer and Node.js must be 22.19 or newer. Both `ffmpeg` and `ffprobe` must be on `PATH`. This guide uses `python3`; substitute `python` if that is the command on your system.

Then download and extract the [v1.0.5 standalone ZIP](https://github.com/aliibtisam1001/reel-editor-skill/releases/download/v1.0.5/reel-editor-skill-1.0.5.zip) outside any repository checkout and follow the main README, using new absolute paths for the sample workspace and render output:

```sh
python3 "<extracted-folder>/reel-editor/scripts/reel.py" setup
python3 "<extracted-folder>/reel-editor/scripts/reel.py" doctor
python3 "<extracted-folder>/reel-editor/scripts/reel.py" sample "<new-sample-workspace>"
python3 "<extracted-folder>/reel-editor/scripts/reel.py" verify "<new-sample-workspace>" "0.2,2,4.5,7.5,10.5"
python3 "<extracted-folder>/reel-editor/scripts/reel.py" render "<new-sample-workspace>" "<new-output>.mp4"
```

`setup` installs the pinned HyperFrames CLI inside the extracted `reel-editor/` folder. The first `verify` or `render` downloads a Chrome headless shell into `~/.cache/hyperframes/chrome`; no system Chrome is required. Initial dependency and browser downloads need internet access.

The installation link above now uses v1.0.5. The contributor's recorded Ubuntu
CLI test below used v1.0.4; that standalone Ubuntu test has not been rerun for
v1.0.5.

## Tested environment (2026-12-29)

Evidence: local CLI run from a fresh `bash` session with a clean environment, using the public v1.0.4 ZIP in a new temporary directory outside any repository checkout. The ZIP's SHA-256 was `323780de034847948e5a500c202016566718425ea9662719e2f71de28e7bce57`. The redacted test results and limitations were also posted in the [issue #8 test report](https://github.com/aliibtisam1001/reel-editor-skill/issues/8#issuecomment-8208149614).

| Item | Tested value |
|---|---|
| Mode | Local physical laptop, CLI-only; not a VM, container, or cloud runner |
| Ubuntu | 26.04.1 LTS (Resolute Raccoon) |
| Architecture | x86_64 (amd64), kernel 7.0.0-56-generic |
| Shell | Fresh non-interactive `bash` session with a clean environment and the documented tools on `PATH` |
| Python | 3.14.4 (`/usr/bin/python3`, Ubuntu 26.04 package) |
| Node.js / npm | v22.22.1 / 9.2.0 (`/usr/bin/node`, `/usr/bin/npm`, Ubuntu 26.04 packages) |
| FFmpeg / ffprobe | 8.0.1-3ubuntu2 (`7:8.0.1-3ubuntu2`, Ubuntu 26.04 package) |
| Browser | Auto-downloaded Chrome headless shell 158.0.8127.107 on first `verify`; `HYPERFRAMES_BROWSER_PATH` was unset and no system Chrome was installed |
| Skill | Public standalone ZIP, v1.0.4 (39 files) |

Results, all with exit code 0: `setup`, `doctor`, `sample`, `verify`, and `render`. `doctor` reported `ok: true`, Python 3.14.4, Node v22.22.1, FFmpeg/ffprobe paths, the installed skill-local HyperFrames CLI path, and `next_steps: []`. `verify` reported `check_ok: true`, zero lint/runtime/layout errors, contrast 25/25, and 6 snapshots plus a contact sheet; its only finding was the expected `audio_none` info for the silent sample. The rendered sample probed as H.264, 1080x1920, 30 fps, 12.000 seconds, 992,907 bytes, with no audio stream. Progress output stayed on stderr and JSON stayed on stdout. No setup, doctor, verify, or render warnings or errors were observed.

### Limits of this test

- This was not a clean-machine install. Ubuntu 26.04.1, Python, Node.js, and npm were already installed. The `sudo apt install` command above was not run; the fresh-session run used Ubuntu 26.04's FFmpeg 8.0.1 binaries and runtime libraries extracted from the archive packages into a user-local path because this machine already had tools and package installation was unavailable. An earlier run of the same ZIP also passed with a pre-existing static FFmpeg/ffprobe 7.0.2.
- The npm cache was not cleared. The first `verify` downloaded the headless browser into `~/.cache/hyperframes/chrome`; later runs reused that cache. No pre-existing system Chrome was installed or selected.
- Not tested: other Ubuntu releases or architectures, coding-agent discovery, spoken edits, local ASR, optional OpenCV face detection (`doctor` reported `optional.opencv: false`), or optional speech models.
