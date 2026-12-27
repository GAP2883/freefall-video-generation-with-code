# Freefall Video Generation with Code

**ChatGPT-directed creative production + safe local rendering on an Android phone.**

The goal is simple: provide a script; ChatGPT acts as creative director, prepares a validated storyboard and shot plan, and sends it through the authenticated ChatGPT Termux Bridge. The phone performs bounded local work with FFmpeg and the Freefall Cinematic Engine (FCE). The design prioritizes predictable resource use and never exposes arbitrary shell execution.

> **Current status:** FCE v0.1.1 and the storyboard utility have been tested locally on the phone. The current renderer converts one generated still image into a short H.264 video with a zoom/pan effect. This is not yet a complete multi-shot generative film pipeline. Bridge-side storyboard transfer code has been merged and deployed, but the phone supervisor did not respond during the latest check, and the ChatGPT tool schema has not yet appeared in this session.

## Repository contents

- `docs/architecture.md` — system design and workflow.
- `docs/current-status.md` — verified implementation vs planned work.
- `docs/phone-setup.md` — safe Termux setup and operating limits.
- `docs/bridge-integration.md` — authenticated transfer design and limitations.
- `docs/safety.md` — phone resource and execution boundaries.
- `examples/devotional-script-hi.txt` — sample Hindi script.
- `examples/devotional-storyboard-director.json` — director storyboard example (the original phone-side file validated as two scenes / eight shots; this repository copy still needs schema revalidation).
- `ROADMAP.md` — next implementation stages.

The FCE source currently lives on the phone at `~/Freefall-Cinematic-Engine`. It has **not** been copied into this repository yet because the phone supervisor was unreachable during the export attempt. This repository therefore starts with the verified architecture, documentation, and example artifacts; it does not pretend the local Python source has already been mirrored.

## Design principles

1. ChatGPT handles creative direction and planning; the phone handles bounded rendering.
2. No arbitrary remote shell tool.
3. Fixed project root and allowlisted operations only.
4. Validate storyboards before importing or rendering.
5. One render at a time; resource checks before work.
6. Never overwrite existing project files automatically.
7. Preserve existing repositories and Render services.

## Related projects

- [ChatGPT Termux Bridge](https://github.com/GAP2883/chatgpt-termux-bridge)
- [Freefall AI Video Studio](https://github.com/GAP2883/freefall-ai-video-studio)

## License

No license has been selected yet. Until one is added, normal copyright applies.
