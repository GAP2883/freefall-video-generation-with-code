# Architecture

## Production flow

```text
User script
   |
   v
ChatGPT creative director
   |  interprets story, language, tone, pacing, visual continuity
   v
Storyboard JSON (fce.storyboard.v1)
   |  schema + safety validation
   v
Authenticated ChatGPT Termux Bridge
   |  fixed MCP operation; authenticated device polling
   v
Termux agent on Android
   |  fixed import path; no arbitrary shell
   v
Freefall Cinematic Engine (FCE)
   |  resource preflight + render lease
   v
FFmpeg output (MP4)
   |
   v
Future: bounded output retrieval back to ChatGPT
```

## Responsibilities

### ChatGPT
- Turn a supplied script into a coherent film treatment and storyboard.
- Define scenes, shots, camera intent, lighting, sound intent, transitions, and asset requirements.
- Keep dialogue and narration faithful to the supplied script.
- Use a storyboard schema and validate before transfer.
- Avoid claiming an output exists until the phone reports a completed render and the output is verified.

### Termux Bridge
- Authenticated device job queue.
- Fixed, narrowly scoped operations.
- Transfers bounded storyboard payloads.
- Validates project slugs and payload size.
- Never accepts arbitrary shell commands or arbitrary filesystem paths.

### Phone / FCE
- Runs on-device Python and FFmpeg.
- Checks storage, available memory, thermal readings, and render lock.
- Generates procedural assets and renders only within the configured limits.
- Keeps project files under the FCE project directory.

## Current implementation boundary

The FCE CLI exposes `doctor`, `demo`, and `render-storyboard`. The first multi-shot renderer reads a validated storyboard and an asset manifest, resolves one still image per shot within the project directory, renders individual H.264 segments, concatenates them, and verifies the final duration. It applies storage/RAM/thermal checks and the SQLite single-render lease. The asset manifest must map shot asset IDs to project-relative image paths.

This is a still-image timeline, not generative video: it does not create per-shot images, animate characters between poses, synthesize dialogue/music, or mix audio/subtitles. The storyboard package builds, validates, and reports JSON, but its initial script parser is structural rather than a semantic film director. ChatGPT/director input supplies the creative fields.

The timeline implementation and asset-path tests are in the repository. A clean CI run and a low-temperature phone validation are still required before enabling remote render actions. Video retrieval remains future work.
