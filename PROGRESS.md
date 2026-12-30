# ZIM EDU Progress and Handoff

## Current focus
Phase 27 — Production readiness, reliability and observability.

## Completed in this phase branch
- Added a dedicated lightweight API liveness probe at `/api/health/live/`; it confirms the Django process can respond without depending on PostgreSQL.
- Preserved `/api/health/` as the backward-compatible database readiness probe.
- Added regression tests for liveness independence, GET-only behaviour and safe readiness failure responses.
- Added a Celery worker health check to Docker Compose using a broker-mediated worker ping.
- Kept API readiness and worker health distinct so an unhealthy worker is visible to container orchestration rather than being hidden by the API health endpoint.

## Verification status
- CI is running on this phase branch; do not merge until all required checks pass.
- No staging environment is connected to this session. No live load, failover, backup restore or disaster-recovery test has been performed.
- Worker health check behaviour must be observed in the target Docker environment; Compose validation alone does not prove a running worker remains healthy.
- The existing single-host private media volume still prevents safe multi-host API scaling.
- The temporary Pillow dependency-audit exception remains documented in `SECURITY.md`.

## Next steps
1. Complete CI and fix all failures.
2. Validate worker health transitions during Redis/worker restart in an isolated staging environment.
3. Add authenticated synthetic load scenarios and run k6 against staging.
4. Add centralised application/worker/database metrics, alerting and log correlation.
5. Verify database and private-media backup restoration.
6. Implement shared private object storage and production load balancing before horizontal multi-host rollout.
7. Keep deployment blocked until the operational release gates are demonstrated.
