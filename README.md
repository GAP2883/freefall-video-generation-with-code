# Freefall Video Generation with Code

**ChatGPT-directed creative production + safe local rendering on an Android phone.**

Provide a script; ChatGPT acts as creative director, prepares a validated storyboard and shot plan, and sends it through the authenticated ChatGPT Termux Bridge. The phone performs bounded local work with FFmpeg and the Freefall Cinematic Engine (FCE). The design prioritizes predictable resource use and never exposes arbitrary shell execution.

> **Current status:** The phone-side FCE v0.1.1 source and FCE Storyboard v0.2.0 source are mirrored here. The original still-image renderer has passed a 2-second 720p H.264 phone smoke test. A separate multi-shot timeline renderer is now implemented in this repository and has CLI/unit-test coverage in CI; it assembles imported still images with restrained camera motion. It has **not yet passed an end-to-end render on the phone**. The Bridge provides authenticated storyboard transfer and bounded read-only source export.

## Repository contents

- `fce/` — phone-side procedural image and environment generators, optional parallax/character/effects pipeline, resource safety checks, job store and FFmpeg renderer.
- `fce_storyboard/` — offline script-to-storyboard drafting, validation and Markdown reporting utility.
- `tests/` — original phone-side tests for landscape output, resource inspection and thermal sensor filtering.
- `phone-projects/devotional-test/` — source Hindi script, initial structural storyboard, director-edited storyboard, report and asset manifest exported from the phone.
- `docs/` — architecture, setup, bridge integration, current status and safety.
- `examples/` — portable sample script and storyboard examples.
- `ROADMAP.md` — next implementation stages.

## Quick start

Install Python 3.10+, FFmpeg (with `libx264`), and the dependencies:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e .
python -m fce doctor
python -m fce thermal-diagnose
```

Create a bounded local demo:

```bash
python -m fce demo --output ./exports/fce-demo.mp4 --seconds 2
```

Draft and validate a storyboard:

```bash
python -m fce_storyboard build --script examples/devotional-script-hi.txt --title "Devotional Test" --output ./projects/devotional-test
python -m fce_storyboard validate ./projects/devotional-test/storyboard.json
```

The first multi-shot renderer is available for **imported still-image assets**. Add an `id` and project-relative `path` for each image in the project's asset manifest; every shot must reference at least one matching asset ID in its `assets` array:

```json
{
  "schema_version": "fce.assets.v1",
  "assets": [
    {"id": "village_dawn", "path": "assets/village-dawn.png"},
    {"id": "radha_closeup", "path": "assets/radha-closeup.png"}
  ]
}
```

Then render the timeline:

```bash
python -m fce render-storyboard --storyboard ./projects/devotional-test/storyboard.json --assets ./projects/devotional-test/asset-manifest.json --output ./exports/devotional-preview.mp4
```

This renders each shot as a separate H.264 segment and concatenates them into one MP4. It uses one still image per shot with restrained camera motion; it does not create the images or synthesize motion between different poses.

## Design principles

1. ChatGPT handles creative direction and planning; the phone handles bounded rendering.
2. No arbitrary remote shell tool.
3. Fixed project root and allowlisted operations only.
4. Validate storyboards before importing or rendering.
5. One render at a time; resource checks before work.
6. Never overwrite existing project files automatically.
7. Preserve existing repositories and Render services.

## Current limitations

- The multi-shot timeline renderer supports imported still-image assets only. It validates project-contained asset paths, limits phone renders to 30 shots / 60 seconds / 1280×720 / 30 fps, uses a single-render lease, checks resources, and verifies the final MP4. The renderer has not yet been validated end-to-end on the phone.
- The storyboard parser creates a conservative structural draft, not semantic creative direction. ChatGPT/director input fills the creative fields.
- The production-preview branch adds locally drawn textured scene plates, Hindi eSpeak dialogue, a synthesized audio bed, and mandatory audio/video verification. The visuals remain stylized procedural illustrations, not photorealistic footage; body/face animation and lip-sync are not implemented.
- The local phone source and sample files were exported through bounded, read-only Bridge operations. The repository copy should still be independently installed and tested on a clean environment before release.

## Related projects

- [ChatGPT Termux Bridge](https://github.com/GAP2883/chatgpt-termux-bridge)
- [Freefall AI Video Studio](https://github.com/GAP2883/freefall-ai-video-studio)

## License

No license has been selected yet. Until one is added, normal copyright applies.

## Integrated FCE v5–v8 development branch

The draft branch `feature/fce-v5-v8-integrated` adds optional development modules:

- **v5 environments:** transparent procedural dressing plates for forest, desert, temple, village and mountain; select a shot's `biome` field when using parallax mode.
- **v6 characters:** streamed stylized 2D rig clips (walk/run/idle/wave); select `render_mode: "PARALLAX_CHARACTER"` and a `character` object on the shot. This is not photorealistic character synthesis.
- **v7 director:** set `creative_direction.auto_director: true` to add heuristic camera and continuity metadata. Review all choices; this is deterministic rule-based direction, not semantic AI.
- **v8 effects:** select allowlisted `effects` per parallax shot: `rain`, `snow`, `embers`, `film_grain`, `vignette`, `warm_grade`, `cool_grade`.

These capabilities are optional and not yet validated as an end-to-end phone render. Existing resource gates and output verification remain mandatory. Run unit tests and phone diagnostics before any render; begin at 640x360 / 24 fps / 15 seconds.
