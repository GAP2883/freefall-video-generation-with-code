# FCE v4 layered-parallax preparation

This branch adds a phone-conscious procedural scene path without changing the
existing v3 renderer or its outputs.

## Included
- Procedural RGBA background, middle-ground and foreground planes.
- Independent bounded camera drift per plane (parallax) rendered by FFmpeg.
- Restrained water glints, contrast/saturation grading, vignette, sharpening
  and fine temporal grain.
- Optional timeline cross-fades via `format.transition_seconds` (0–1 seconds); the
  existing hard-cut/stream-copy path remains the default.
- Explicit dimension, frame-rate, CRF and file-existence guards.
- Unit tests for layer dimensions, alpha transparency and invalid sizes.

## Current scope
The new path is an opt-in renderer module. Existing storyboard rendering remains
unchanged until a separate integration change is reviewed and tested. It does
not generate human characters or photorealistic faces. No video render is run
during preparation.

## Phone-first render profile
Start with 640x360, 24 fps, 15 seconds, three planes and CRF 25. Run the full
test suite and FCE resource doctor on the phone before rendering. Never bypass
the renderer's RAM, thermal, storage, output-integrity or overwrite checks.
