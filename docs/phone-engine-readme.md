# Freefall Cinematic Engine (FCE)

A phone-first, resource-aware script-to-video engine. This first build is **FCE 0.1 foundation**:
- Generates an original procedural cinematic landscape locally (no image-generation API).
- Animates that still image into an MP4 using FFmpeg.
- Checks free storage, available RAM, and accessible thermal sensors before rendering.
- Keeps jobs and status in a local SQLite database.
- Uses conservative defaults: 720p, 24 fps, one scene at a time, 5 GiB storage reserve.

This is a foundation, not yet the complete automatic screenplay/character/audio studio. Later releases add script breakdown, reusable characters, scene plans, audio, subtitles, and the restricted ChatGPT bridge interface.

## Requirements

- Android with Termux, or Linux/macOS/Windows with Python 3.10+
- Python packages: Pillow, NumPy
- FFmpeg with `libx264` encoder available on PATH
- At least 5 GiB free disk space reserved for the device

On Termux:
```bash
pkg update
pkg install python ffmpeg
```

In the project directory:
```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## First checks

```bash
python -m fce doctor
```

This reports Python, Pillow, NumPy, FFmpeg, available RAM, free storage, and accessible temperature sensors. It does not render or modify existing projects.

## First local video

```bash
python -m fce demo --output ./exports/fce-demo.mp4 --seconds 10
```

The command creates a project-local source PNG, then an MP4. Default output is 1280x720 at 24 fps. It refuses to render if the storage reserve, memory safety threshold, or thermal guard is breached.

For a portrait test:
```bash
python -m fce demo --output ./exports/fce-demo-vertical.mp4 --width 720 --height 1280 --seconds 10
```

## Safety defaults

- Minimum free storage after planning: 5 GiB.
- Minimum available RAM before render: 700 MiB.
- Ignore Qualcomm policy/limiter zones (including `lmh-dcvs`, `*-step`, `*-lowf`, and invalid vendor values).
- Apply separate stop limits to CPU (70°C), GPU (65°C), battery (45°C), skin (42°C), and other valid sensors (60°C).
- One render process at a time (SQLite lease).
- H.264 software encoding (`libx264`) for compatibility.
- No arbitrary shell execution, no network calls, no cloud image APIs.
- The engine only writes inside the output/project directory you specify.

These thresholds are conservative starting points, not a guarantee against every Android OEM power-management or thermal behavior. Keep Termux in the foreground for initial tests. Do not run a long render while the phone is hot or low on battery.

## Project layout

```text
fce/
  __main__.py
  cli.py
  config.py
  safety.py
  jobs.py
  image_studio/
    landscape.py
  renderer/
    ffmpeg.py
tests/
exports/
projects/
```

## Current scope

FCE 0.1 can create a procedural landscape and turn it into a simple camera-motion MP4. It does not yet create photorealistic neural AI images, human-like animated characters, dialogue, music, or full multi-scene films. Those will be developed as separate, testable stages.

## Existing projects

Install this repository in its own directory. Do not copy it over Freefall Brain, Termux Bridge, My Mobile Render Cloud, or any other existing repository.
