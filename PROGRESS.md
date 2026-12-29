# ZIM EDU Progress and Handoff

## Current focus

Harden the AI tutor's outbound provider connection.

## Completed

- Merged PR #46: teaching prompt improvements, citation-to-source-card consistency, deterministic tutor harness tests, repository agent instructions and evaluation protocol.
- Added a follow-up change on `feature/ai-provider-endpoint-hardening` to require credential-free HTTPS provider endpoints and disable HTTP redirects, preventing accidental bearer-token forwarding to redirected destinations.
- Added deterministic tests for accepted/rejected endpoint forms and redirect refusal.

## Verification

- PR #46 merged by squash; merge commit: `988e5f1fdf2d1fc620e39edb1402a75f8e537e0f`.
- Previous CI run passed frontend build, backend checks, migration consistency, container builds and Compose validation.
- Current endpoint-hardening change is awaiting its own CI run.
- Live-provider educational evaluation remains outstanding and must use synthetic school resources.

## Next steps

1. Review the endpoint-hardening diff and run backend and frontend CI.
2. Fix any failures before merge.
3. Continue the documented tutor evaluation and remaining Phase 25 security work.
4. Do not claim production readiness until operational and live-provider gates are satisfied.
