# Phone safety and resource limits

FCE is designed for constrained Android hardware. A successful small demo does not imply that a long or complex render is safe.

## Development guardrails

- Keep at least 5 GiB free storage before rendering.
- Run one render at a time; use the SQLite render lease.
- Begin with 720p at 24 fps and short test durations.
- Check available RAM and thermal sensors before each render.
- Stop or defer rendering if the device is hot, memory is low, or storage is near the minimum.
- Let the phone cool between tests.
- Do not run large local AI image/video models on the phone unless separately profiled.
- Prefer ChatGPT/cloud-side creative planning and phone-side bounded FFmpeg composition.

## Execution security

- No remote arbitrary shell execution.
- Fixed Python module invocations only.
- Fixed FCE root and project subdirectories.
- Strict project slug validation.
- Payload size limits and storyboard schema validation.
- Refuse overwrites.
- Verify output with ffprobe before reporting success.

## Known hardware observation

A previous short render reported a sensor around 53.1°C. Sensor interpretation on Android can be imperfect, but this is sufficient reason to use conservative render durations and cooling intervals rather than attempting a long batch.
