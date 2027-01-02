# macOS setup

This page documents the Homebrew setup for macOS and the exact environment in which the standalone CLI was tested. The test was a **cloud, CLI-only** run on a GitHub-hosted macOS runner using only the synthetic sample. It was not a clean-machine or physical-Mac install, and coding-agent discovery was not tested.

## Install prerequisites with Homebrew

Install [Homebrew](https://brew.sh/) first if `brew --version` fails. Then install Python 3.12, Node.js, and FFmpeg:

```sh
brew install python@3.12 node ffmpeg
```

Add Homebrew to your shell profile and open a new terminal. On Apple silicon, Homebrew normally uses `/opt/homebrew`:

```sh
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
```

On Intel Macs, Homebrew normally uses `/usr/local`, so use `/usr/local/bin/brew` in the line above instead. The Intel prefix was not part of the tested run below. If you are unsure, run `brew --prefix` and use the `brew` executable under that prefix.

In the new terminal, verify the tools and their paths:

```sh
python3.12 --version
node --version
npm --version
ffmpeg -version
ffprobe -version
command -v python3.12 node npm ffmpeg ffprobe
```

Substitute `python3.12` for `python` in the commands in the main README. If a command is not found, check that the `brew shellenv` line matches `brew --prefix` and that you opened a new terminal after adding it.

Then download and extract the [v1.0.5 standalone ZIP](https://github.com/aliibtisam1001/reel-editor-skill/releases/download/v1.0.5/reel-editor-skill-1.0.5.zip) outside any repository checkout and follow the main README, using new absolute paths for the sample workspace and render output:

```sh
python3.12 "<extracted-folder>/reel-editor/scripts/reel.py" setup
python3.12 "<extracted-folder>/reel-editor/scripts/reel.py" doctor
python3.12 "<extracted-folder>/reel-editor/scripts/reel.py" sample "<new-sample-workspace>"
python3.12 "<extracted-folder>/reel-editor/scripts/reel.py" verify "<new-sample-workspace>" "0.2,2,4.5,7.5,10.5"
python3.12 "<extracted-folder>/reel-editor/scripts/reel.py" render "<new-sample-workspace>" "<new-output>.mp4"
```

The installation steps above now use v1.0.5. The recorded macOS test below used
v1.0.0; it has not been rerun on macOS for v1.0.5.

## Tested environment (2026-12-26)

Evidence: [GitHub Actions run 51942576876](https://github.com/ShashankS1011/reel-editor-skill/actions/runs/51942576876) in a contributor fork. The temporary workflow downloaded the public `reel-editor-skill-1.0.0.zip` release asset, extracted it outside a checkout, and ran the synthetic sample only.

The downloaded ZIP's SHA-256 was `9433fc1e3aacd0835f5d91f5c816ed07da91ae39f87558292aabdda276b5e527`, matching the released package. That package pins HyperFrames **0.10.65**.

| Item | Tested value |
|---|---|
| Mode | Cloud (GitHub-hosted `macos-26` runner), CLI-only |
| macOS | 26.7.3 (build 25G342), image `20261215.0569.1` |
| Architecture | `arm64` |
| Shell | `zsh` login shell for version checks and CLI commands |
| Homebrew | 7.0.21, prefix `/opt/homebrew` |
| Python | 3.12.16 (`/opt/homebrew/bin/python3.12`) |
| Node.js / npm | v26.15.0 / 11.21.3 (`/opt/homebrew/bin/node`, `/opt/homebrew/bin/npm`) |
| FFmpeg / ffprobe | 9.1 / 9.1 (`/opt/homebrew/bin/ffmpeg`, `/opt/homebrew/bin/ffprobe`) |
| Pre-existing Chrome | `/Applications/Google Chrome.app` existed before setup; `doctor` does not check browsers |
| Skill | Public standalone ZIP, v1.0.0 |

Results, all with exit code 0: `setup`, `doctor`, `sample`, `verify`, and `render`. `doctor` reported `ok: true`, Python 3.12.16, Node v26.15.0, FFmpeg/ffprobe paths, and the installed skill-local HyperFrames CLI path. Browser operation was demonstrated by successful verification and rendering, rather than a `doctor` browser check. Optional speech tools and models were not checked or exercised. `verify` reported `check_ok: true`, contrast 25/25, and 6 snapshots. The rendered synthetic sample probed as H.264, 1080x1920, 30 fps, 12.000 seconds, 1,007,575 bytes.

### Limits of this test

- Homebrew, Python, Node.js, and Chrome were already present on the runner image; FFmpeg was not on `PATH` before `brew install python@3.12 node ffmpeg`. This does not prove a clean-machine install.
- `setup` printed an npm warning that esbuild install scripts were not covered by `allowScripts`; setup, verify, and render still exited 0 in this run.
- Not tested: coding-agent discovery, speech transcription, paths containing spaces, Intel Macs, or a physical/local Mac.
