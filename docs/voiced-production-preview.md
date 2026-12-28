# Voiced procedural production preview

This branch introduces the first end-to-end preview pipeline beyond the original three-still smoke test.

## What it does

- Reads the director storyboard and validates it before production.
- Creates one locally generated, layered, textured scene plate for each shot.
- Renders separate H.264 shot segments with restrained camera movement.
- Synthesizes Hindi dialogue with eSpeak NG and generates a simple local drone/ambience bed.
- Mixes audio with AAC, then checks the final MP4 with ffprobe.
- Refuses silent exports, serializes jobs with the SQLite render lease, and rechecks phone resource limits during the job.

## Termux dependency

Install eSpeak NG once:

```bash
pkg install espeak-ng
```

The existing Python dependencies (Pillow and NumPy) and FFmpeg/ffprobe are required.

## Preview command

```bash
python -m fce render-production \
  --storyboard ./projects/devotional-test/storyboard-director.json \
  --output ./exports/devotional-voiced-preview.mp4
```

The current phone preview is deliberately bounded to 12 shots, 45 seconds, 1280×720, and 24 fps. Existing output files are never overwritten.

## Quality boundary

This is a procedural illustrated animatic, not a finished cinematic film. The scene plates are algorithmically painted with gradients, layered landscapes/temple architecture, river texture, a consistent back-facing Radha motif, and diya lighting. They are not photorealistic. eSpeak NG Hindi is intelligible but synthetic; it is not a professional actor voice. Character body animation, expressive faces, lip-sync, true camera parallax, transitions, subtitles, and cinematic music production remain future stages.

The command will not claim a finished result just because FFmpeg exits successfully: it requires both audio and video streams, a plausible duration, and a nontrivial output size. No long render should be attempted until the phone passes FCE's live safety checks.
