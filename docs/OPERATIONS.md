# ZIM EDU operations and readiness

## Health endpoint

`GET /api/health/` is a readiness probe. It returns HTTP 200 only when Django can establish a connection to the configured database. If the database is unavailable, it returns HTTP 503 with a generic response. Database exception details are intentionally not returned to unauthenticated callers.

The endpoint is not a deep diagnostic interface and does not disclose schema, host, credentials, SQL errors or internal paths.

## Container checks

The API and frontend images have Docker health checks. Compose waits for PostgreSQL health before starting the API and for API health before starting the frontend. These checks verify process/dependency readiness; they do not replace synthetic user-journey tests.

## Release verification

Before each production release:

1. Review the exact commit and pull-request checks.
2. Take and verify a database backup and a matching private-media backup.
3. Review `python manage.py migrate --plan` in the release environment.
4. Apply migrations once as a controlled release operation.
5. Confirm all containers are healthy and inspect logs for startup errors.
6. Test login, role-based access, student assessment submission, teacher marking, parent-linked results, resource downloads and password recovery.
7. Confirm the frontend bundle contains no backend credentials or private configuration.
8. Record release identifier, migration outcome and backup location in the operations log.

## Incident response

If readiness fails, inspect API and database container health and logs from the trusted host. Do not expose raw database errors in the public API. Restore from backup only after assessing data-loss implications and preserving the current database for investigation where possible.


## Daily billing reminder job

Production operators should configure the daily host cron entry documented in `docs/COMMERCIAL_OPERATIONS.md`. Run the command with `--dry-run` before enabling the schedule, confirm the target schools and administrator email addresses, then monitor the job exit status and log. SMTP delivery remains disabled until the backend environment setting is explicitly enabled. The job is idempotent, but operators should still monitor failed email delivery records in Django admin and verify the host scheduler is running.


### Partner payout controls
- Review payout requests only after checking the partner agreement and available balance.
- Require a second platform administrator to approve a payout request; a separate administrator records completion.
- Verify the actual bank/EcoCash transaction externally before recording the payment reference.
- Keep destination labels non-sensitive; never store full account numbers, wallet credentials, PINs or secrets in the app.
- Reconcile CSV statements against external provider statements and retain those statements under the organization's financial record-retention policy.
