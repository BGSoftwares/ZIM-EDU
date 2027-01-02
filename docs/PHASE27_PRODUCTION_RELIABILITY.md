# Phase 27 — Production reliability and observability

## Health semantics
- `GET /api/health/live/` is a liveness probe. It returns HTTP 200 when Django can serve requests and deliberately does not contact PostgreSQL or Redis.
- `GET /api/health/` remains the readiness probe. It returns HTTP 200 only when the configured database connection can be established, otherwise HTTP 503 with a generic response.
- Keep credentials, hostnames, SQL errors, stack traces and internal paths out of both public responses.

## Celery worker health
The Compose worker health check sends a Celery remote-control ping through the configured broker and requires a `pong` response. This verifies that at least one worker responds to broker control messages; it does not prove every queued task is succeeding or that the Beat scheduler is running. Monitor queue depth, task failures and scheduler execution separately.

The Compose deployment remains a single-host baseline. It does not provide a multi-host load balancer, shared object storage, centralised metrics or alert routing.

## Operational validation still required
Run these checks only in an isolated staging environment:
1. Confirm API liveness remains healthy during a controlled database interruption while readiness becomes unhealthy.
2. Restart Redis and verify worker reconnection, queue recovery and task retry behaviour.
3. Stop the Celery worker and confirm its container health becomes unhealthy; restart it and confirm recovery.
4. Run authenticated synthetic user journeys and a staged k6 ramp with dedicated test accounts.
5. Restore PostgreSQL and private-media backups into a separate recovery environment and verify authorised downloads.
6. Record deployment SHA, timings, request error rate, p95/p99 latency, database connection usage, Redis memory, Celery queue depth and worker failures.

Do not infer production capacity or disaster-recovery readiness from successful CI, container builds or Compose configuration validation.
