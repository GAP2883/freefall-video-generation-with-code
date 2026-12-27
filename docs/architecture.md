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

The current FCE renderer accepts one image and creates a video by looping that still with a zoom/pan effect. The current CLI exposes `doctor` and `demo`. The storyboard package builds, validates, and reports storyboard JSON, but its initial script parser is structural rather than a semantic film director. A hand-directed storyboard can be imported and validated.

A true multi-shot pipeline needs per-shot asset generation, timeline assembly, transitions, audio handling, subtitles, and output verification. It must be implemented and tested before the Bridge offers remote render or video-return actions.
