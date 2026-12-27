# Roadmap

## Phase 1 — project foundation
- [x] Create dedicated GitHub repository.
- [x] Document architecture, current state, setup, and safety boundaries.
- [x] Add sample Hindi script and director storyboard.
- [ ] Export the actual FCE Python source from the phone into this repository.
- [ ] Add reproducible tests and CI for the exported source.

## Phase 2 — restore verified phone bridge
- [x] Merge secure storyboard transfer implementation into the existing Bridge repository.
- [x] Render reports deployed commit live.
- [ ] Restore/verify phone supervisor and updated agent.
- [ ] Confirm FCE doctor through the deployed Bridge.
- [ ] Send sample storyboard through ChatGPT and validate it on the phone.

## Phase 3 — multi-shot rendering
- [ ] Define shot asset contract and deterministic timeline format.
- [ ] Generate or import per-shot visual assets.
- [ ] Render individual shot clips with bounded FFmpeg settings.
- [ ] Assemble clips, transitions, audio, subtitles, and narration.
- [ ] Verify duration, frame rate, resolution, codecs, and file size.
- [ ] Add cancellation, resumable jobs, and cleanup for partial outputs.

## Phase 4 — output retrieval
- [ ] Add authenticated, size-limited video artifact retrieval.
- [ ] Use chunked transfer and integrity hashes.
- [ ] Verify final MP4 before making it available in ChatGPT.
- [ ] Add retention and cleanup policy.

## Phase 5 — director workflow
- [ ] User provides only a script and optional creative constraints.
- [ ] ChatGPT produces director's treatment and storyboard.
- [ ] User approves creative plan when needed.
- [ ] Bridge sends storyboard to phone.
- [ ] Phone renders only if preflight passes.
- [ ] ChatGPT reports the actual result and provides the verified video artifact.

No phase should bypass phone safety checks or enable arbitrary remote shell execution.
