# Phone setup (Termux)

Target device used during development: OnePlus 7 GM1901, Android 12, Termux, Python 3.13.13, FFmpeg 8.1.2.

## Existing local project

The FCE project is currently located at:

```text
~/Freefall-Cinematic-Engine
```

The virtual environment is:

```text
~/Freefall-Cinematic-Engine/.venv
```

The storyboard utility is installed in the project tree as `fce_storyboard`.

## Verify installation

From Termux:

```bash
cd ~/Freefall-Cinematic-Engine
source .venv/bin/activate
python -m fce doctor
python -m pytest -q
python -m fce_storyboard --help
```

## Existing commands

```bash
python -m fce doctor
python -m fce demo --output ./exports/phone-smoke.mp4 --seconds 2
python -m fce_storyboard validate projects/devotional-test/storyboard-director.json
python -m fce_storyboard report projects/devotional-test/storyboard-director.json
```

The demo is a single procedural still with a camera move, not a multi-shot film.

## Important

Do not run a long render until doctor reports adequate free storage, memory, and safe thermal conditions. Use one render at a time. Keep the phone cool and avoid charging under heavy load. The exact safety thresholds are documented in [safety.md](safety.md).

This guide describes the already-existing local project. It does not instruct the user to overwrite or reinstall it.
