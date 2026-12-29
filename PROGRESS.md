# ZIM EDU Progress and Handoff

## Current focus

Performance and horizontal scalability foundation (Phase 26), following privileged-role security hardening.

## Completed in this work branch

- Added Redis-backed Django cache configuration for production and local-memory development fallback.
- Added Celery app discovery, a retrying task for the idempotent daily subscription-notification command, and worker/beat services.
- Added composite indexes for school-scoped enrolment, attendance and fee-payment query patterns.
- Added a k6 ramp profile and infrastructure tests for the cache and subscription task.
- Added a performance/scaling runbook describing cache safety, index validation, load-test gates and multi-host storage requirements.

## Verification status

- Changes are committed to `feature/phase26-performance-scalability-foundation`.
- CI has not yet completed for this branch. Do not merge until backend tests, migration consistency, frontend build, container builds and Compose validation pass.
- The k6 script has not been executed against staging; no measured capacity or performance SLO is claimed.
- Endpoint-level cache usage and invalidation are not yet implemented. Shared Redis cache infrastructure is configured only.
- Multi-host scaling is not yet production-ready: private media still uses a single-host Docker volume and a production load balancer/object-storage migration remain required.

## Next steps

1. Run CI and fix every failure.
2. Validate migrations and query plans against representative PostgreSQL staging data.
3. Run the k6 profile in staging and record results.
4. Add tenant-safe cache use to selected read-heavy endpoints with invalidation tests.
5. Complete shared object storage, production load balancing, connection pooling and monitoring before multi-host rollout.
