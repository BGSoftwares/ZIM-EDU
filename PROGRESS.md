# ZIM EDU Progress and Handoff

## Current focus

Phase 25 privileged-role MFA enforcement and the remaining security review.

## Completed

- Merged PR #46: AI tutor pedagogy, citation/source-card consistency, deterministic harness tests and evaluation protocol.
- Merged PR #47: credential-free HTTPS provider endpoint validation and redirect refusal.
- Merged PR #45: billing and learner-progression cross-school tenant-isolation regressions.
- Added role-specific MFA enforcement checks to shared API permission classes for platform administrators, school administrators, finance officers and content managers.
- Added backend-only deployment flags and regression tests proving protected permission classes deny privileged roles without MFA when enforcement is enabled.

## Verification

- PR #45 squash merge: `12c277cb4b371e68754653daeac486cfbfb33c5b`.
- PR #46 squash merge: `988e5f1fdf2d1fc620e39edb1402a75f8e537e0f`.
- PR #47 squash merge: `e9eb2e10bfa02bd1cff734675c9c8aad4438fa5b`.
- Privileged MFA guardrail changes are on `feature/phase25-privileged-mfa-guardrails` and require CI before merge.
- MFA enforcement remains opt-in until all affected users complete enrollment and recovery testing.
- Live AI-provider evaluation remains outstanding and must use synthetic school resources.

## Remaining Phase 25 work

1. Complete API role/MFA coverage and confirm every privileged write route uses the shared permission gates or a stricter dedicated permission.
2. Review private upload/download storage, security headers, throttling and backend secret handling.
3. Run full backend security regression tests, frontend build, migration checks, container builds and Compose validation.
4. Arrange independent security review before declaring Phase 25 complete.

Do not claim production readiness until operational and live-provider gates are satisfied.
