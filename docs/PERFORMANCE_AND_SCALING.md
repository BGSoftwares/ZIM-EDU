# Performance, background processing and scaling

## What this change provides

- Redis-backed Django cache configuration for production and local-memory cache for development.
- Celery worker and beat services using Redis as broker/result backend.
- A retrying, idempotent Celery task for the existing subscription-notification management command.
- Composite indexes for common school roster, attendance and fee-payment lookup patterns.
- A k6 baseline load profile and a staging performance runbook.

This is an infrastructure foundation, not proof of production capacity. No load test against a live/staging deployment has been executed by this change.

## Cache policy

Use the shared Redis cache for short-lived, non-sensitive derived data. Cache keys must include the school/tenant identifier and relevant user/role scope whenever output differs by tenant or authorization. Invalidate affected keys on writes; use short TTLs as a safety net.

Do not cache authentication decisions, MFA state, payment verification/settlement state, private resource download authorization, or other security-sensitive mutable state. Never use a client-supplied school identifier as the sole cache scope. The cache is configured but endpoint-level caching should be introduced only with explicit invalidation and tenant-isolation tests.

Production Compose sets `DJANGO_CACHE_BACKEND=redis`. Local development defaults to LocMemCache. Redis cache failures are configured to fail open by default so cache outages do not take down ordinary database-backed reads. The shared Redis instance uses `noeviction` because it also holds Celery broker messages; do not switch it to an eviction policy that can discard queued jobs. Cache writes may fail at the configured memory limit, while TTLs still expire keys. For independent cache eviction, deploy a separate Redis cache instance.

## Background jobs

Run exactly one Celery Beat scheduler per deployment. Celery workers can be scaled independently. The daily subscription-notification task calls the existing idempotent `send_subscription_notifications` management command and retries transient failures with exponential backoff. Existing billing state transitions remain in their transactional application paths; do not move payment settlement into retryable jobs without an idempotency design.

Useful commands:

```bash
docker compose up -d --build
docker compose logs -f worker beat
docker compose exec worker celery -A config inspect ping
```

If a deployment uses more than one host, use a managed/shared Redis endpoint with authentication, TLS and network restrictions. Do not expose Redis publicly.

## Database indexes

Migration `0020_performance_indexes` adds composite indexes for:
- Enrolments filtered by school, class and status.
- Attendance sessions filtered by school, class and date.
- Attendance records filtered by school, session and status.
- Fee payments filtered by invoice and status, ordered by creation time.

Foreign keys and existing uniqueness constraints already create additional indexes. Avoid adding indexes speculatively: each index increases write cost and storage. Before production rollout, capture representative query plans using PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)`, compare latency and inspect `pg_stat_user_indexes`. Run migrations during a controlled maintenance window after taking a verified backup. For large future tables, use PostgreSQL concurrent index creation in a non-atomic migration.

## Load test

The initial k6 script exercises the health endpoint with a ramp of 50, 100, 250 and 500 virtual users. It is a capacity smoke test only; it does not model authenticated dashboards, report-card exports, assessments or uploads.

Install k6, deploy to an isolated staging environment with synthetic data, then run:

```bash
k6 run -e BASE_URL=https://staging.example.org tests/performance/zimedu.js
```

The initial thresholds are p95 under 750 ms, p99 under 1.5 s and under 1% failed requests. Treat these as provisional gates, not measured SLOs. Do not run the 500-user profile against production without explicit approval. Add authenticated scenarios using dedicated synthetic accounts and a secrets-safe k6 secret source before making a release decision. Record API latency, throughput, CPU/memory, PostgreSQL connections/slow queries, Redis memory/evictions and worker queue depth.

## Horizontal scaling

Django/Gunicorn API containers are intended to be stateless. Shared sessions/cache and task broker state belong in Redis; durable application data belongs in PostgreSQL. Scale API replicas behind a production load balancer and scale Celery workers separately. Keep one Beat instance.

The current Compose file is a single-host deployment baseline, not a multi-host orchestrator. Its named `private_media` volume is shared by containers on the same Docker host only. Multi-host scaling requires private shared object storage (S3-compatible or equivalent), authenticated download URLs or an authorization-aware proxy, and a migration of existing media. Do not expose the private media volume through Nginx.

For multi-host production, use a managed PostgreSQL service or dedicated database host, TLS, backups/PITR and connection pooling (for example PgBouncer). Size the total Gunicorn worker and Celery concurrency against the database connection budget. Configure load-balancer health checks, graceful shutdown, rolling deploys, resource limits, autoscaling signals and centralized logs/metrics. Do not assume Docker Compose's `--scale` alone provides a safe production load balancer.

## Release gates

1. Build and run backend tests, migration consistency checks and Compose validation.
2. Apply migrations to a restored staging copy and verify tenant isolation.
3. Run k6 against staging and capture results; investigate threshold failures.
4. Verify Redis restart/recovery, worker retries, Beat single-instance operation and queue monitoring.
5. Verify report/resource files remain private and accessible after API replica restart.
6. Perform backup/restore and object-storage recovery drills before production.
