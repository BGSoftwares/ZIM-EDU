# Phase 27 — Production reliability and observability

## Health semantics
- `GET /api/health/live/` is a liveness probe. It returns HTTP 200 when Django can serve requests and deliberately does not contact PostgreSQL or Redis. Use it to distinguish a dead application process from a dependency outage.
- `GET /api/health/` remains the readiness probe for backwards compatibility. It returns HTTP 200 only when the configured database connection can be established, otherwise HTTP 503 with a generic response. Do not add credentials, hostnames, SQL errors, stack traces or internal paths to either response.
- The API container continues to use the database readiness probe. A process that cannot reach its required database should not be advertised as ready to receive application traffic.

## Celery worker health
The Compose worker health check sends a Celery remote-control ping through the configured broker and requires a `pong` response. This verifies that at least one worker is responding to broker control messages; it does not prove that every queued task is succeeding or that the Beat scheduler is running. Monitor queue depth, task failures and scheduler execution separately.

The Compose file still represents one Docker host. It does not provide a multi-host load balancer, shared object storage, centralised metrics or alert routing.

## Operational validation still required
Run these checks only in an isolated staging environment:
1. Confirm the API liveness probe remains healthy during a controlled database interruption while readiness becomes unhealthy.
2. Restart Redis and verify worker reconnection, queue recovery and task retry behaviour.
3. Stop the Celery worker and confirm its container health becomes unhealthy; restart it and confirm recovery.
4. Run authenticated synthetic user journeys and a staged k6 ramp with dedicated test accounts.
5. Restore PostgreSQL and private media backups into a separate recovery environment and verify authorised downloads.
6. Record deployment SHA, timings, request error rate, p95/p99 latency, database connection usage, Redis memory, Celery queue depth and worker failures.

Do not infer production capacity or disaster-recovery readiness from successful CI, container builds or Compose configuration validation.
