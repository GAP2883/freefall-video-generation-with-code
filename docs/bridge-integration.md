# ChatGPT Termux Bridge integration

Repository: [GAP2883/chatgpt-termux-bridge](https://github.com/GAP2883/chatgpt-termux-bridge)

## Deployed scope

The FCE integration was merged and Render reported the deployment live on 2026-12-28. It adds:

- `fce_phone_doctor()`: fixed, read-only FCE diagnostic operation.
- `fce_storyboard_send(project_slug, storyboard_json)`: bounded storyboard transfer.
- Authenticated device route for retrieving a queued storyboard payload.
- Fixed agent action to write a unique storyboard file inside the existing FCE project.
- Validation through `python -m fce_storyboard validate`.

Safety properties:
- JSON payload maximum 512 KB.
- Project slug restricted to alphanumeric, underscore, and hyphen.
- Fixed root: `~/Freefall-Cinematic-Engine/projects/<slug>`.
- Existing destination files are not overwritten.
- Invalid storyboard is removed after failed validation.
- No arbitrary shell command, host, port, or path is accepted.

## Operational state

Deployment being live only confirms the server revision. The phone supervisor was unresponsive in the latest status and start checks. Therefore the phone agent update and end-to-end transfer are not yet verified.

## Not enabled

Remote rendering and video retrieval are not included. These require a tested multi-shot renderer and bounded output-transfer implementation. Keep those operations disabled until then.
