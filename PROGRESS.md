# ZIM EDU Progress and Handoff

## Current focus

Phase 27 — Production reliability and observability, building on the merged Phase 25–26 security and scalability foundation.

## Completed

- Merged PR #48: privileged-role MFA guardrails and the Phase 26 Redis/Celery/scalability foundation.
- Added a dedicated API liveness endpoint at `/api/health/live/`; it does not depend on PostgreSQL.
- Preserved `/api/health/` as the database readiness endpoint.
- Added regression tests for liveness independence, GET-only behaviour and safe readiness failure responses.
- Added a broker-mediated Celery worker health check to the single-host Docker Compose baseline.

## Verification status

- CI for the original Phase 27 branch passed backend and frontend jobs, including the configured CI pipeline steps.
- Phase 27 is being rebased onto the updated `main` branch through a focused clean PR because its original branch conflicted after PR #48 was squash-merged.
- No staging environment is connected to this session. No live load test, Redis/worker failure drill, backup restore drill, centralised metrics deployment or multi-host storage validation has been performed.
- The existing single-host private media volume still prevents safe multi-host API scaling.
- A temporary, documented Pillow dependency-audit exception remains in `SECURITY.md`; it must be removed when a patched upstream release is available.

## Next steps

1. Complete the clean Phase 27 PR and rerun CI against current `main`.
2. Validate worker health transitions during Redis/worker restart in isolated staging.
3. Run authenticated synthetic load tests and record measured capacity.
4. Add centralised application, worker and database metrics, log correlation and alert routing.
5. Verify PostgreSQL and private-media backup restoration.
6. Implement shared private object storage and production load balancing before multi-host rollout.
7. Keep public deployment blocked until operational release gates are demonstrated.
