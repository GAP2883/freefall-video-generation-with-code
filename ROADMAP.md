# Roadmap

## Phase 1 — project foundation
- [x] Create dedicated GitHub repository.
- [x] Document architecture, current state, setup, and safety boundaries.
- [x] Add sample Hindi script and director storyboard.
- [x] Export the actual FCE Python source from the phone into this repository.
- [x] Add a reproducible GitHub Actions test workflow (first run pending).

## Phase 2 — restore verified phone bridge
- [x] Merge secure storyboard transfer implementation into the existing Bridge repository.
- [x] Deploy the Bridge server and confirm the source-export tools are live.
- [x] Update and restart the phone agent; read-only source export succeeded.
- [x] Confirm FCE doctor through the deployed Bridge.
- [ ] Send sample storyboard through ChatGPT and validate the imported phone file end-to-end.

## Phase 3 — multi-shot rendering
- [x] Define a project-relative shot asset manifest contract.
- [x] Add bounded still-image shot rendering and FFmpeg timeline concatenation.
- [x] Add asset path traversal checks, render lease, resource guards, and duration verification.
- [x] Add unit tests for asset resolution and path escape rejection.
- [x] Confirm CI tests pass on GitHub Actions run #2.
- [ ] Validate a short multi-shot render on the phone after thermal readings are safely below limits.
- [ ] Add transitions, audio, subtitles, narration, and measured dialogue timing.
- [ ] Add cancellation, resumable jobs, and cleanup for partial outputs.

## Phase 4 — output retrieval
- [ ] Add authenticated, size-limited video artifact retrieval.
- [ ] Use chunked transfer and integrity hashes.
- [ ] Verify final MP4 before making it available in ChatGPT.
- [ ] Add retention and cleanup policy.

## Phase 5 — director workflow
- [ ] User provides only a script and optional creative constraints.
- [ ] ChatGPT produces director's treatment and storyboard.
- [ ] Bridge sends storyboard to phone.
- [ ] Phone renders only if preflight passes.
- [ ] ChatGPT reports the actual result and provides the verified video artifact.

No phase should bypass phone safety checks or enable arbitrary remote shell execution.
