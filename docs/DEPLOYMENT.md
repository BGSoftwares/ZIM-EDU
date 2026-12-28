# ZIM EDU container deployment

This guide describes a single-host Docker Compose deployment. It is a production deployment baseline, not a substitute for infrastructure-specific review, a security assessment or a tested disaster-recovery plan.

## Architecture

- PostgreSQL 16 stores application data in the persistent `postgres_data` volume.
- Django runs under Gunicorn in the API container.
- React is built into static assets and served by Nginx.
- Nginx proxies same-origin `/api/`, `/admin/` and `/static/` requests to Django.
- Uploaded learning resources remain in the private `private_media` volume. Do not expose this volume through a public Nginx alias.
- TLS must terminate at a trusted reverse proxy or load balancer in front of the web container.

## Required configuration

Create a deployment-only `.env` file from `.env.example`. Never commit it. At minimum, configure:

- A cryptographically random `DJANGO_SECRET_KEY`.
- Strong, unique, URL-safe `POSTGRES_PASSWORD` (for example, 32 random bytes encoded as hex), plus `POSTGRES_DB` and `POSTGRES_USER`.
- `DJANGO_ALLOWED_HOSTS` with the exact public hostname(s).
- `DJANGO_CSRF_TRUSTED_ORIGINS` with the HTTPS origin(s), including scheme.
- `DJANGO_CORS_ALLOWED_ORIGINS` with the exact browser origin(s).
- SMTP credentials and a verified `DEFAULT_FROM_EMAIL` if email delivery is enabled.
- AI credentials only if the AI service has been approved and configured.

Do not put backend credentials in `VITE_*` variables. Vite variables are embedded in the browser bundle. Do not use the example or CI Django secret in a real deployment.

The Compose file forces `DJANGO_DEBUG=false`, uses PostgreSQL, binds the web port to localhost by default and persists the database and private uploads. The host reverse proxy should connect to the configured localhost port, provide HTTPS, and overwrite `X-Forwarded-Proto` with the externally observed scheme. The application trusts this header only in the Compose deployment, where the web service is bound to localhost; do not expose the web container directly to untrusted networks.

## Build and start

From the repository root:

```bash
docker compose config
docker compose build
docker compose up -d db
docker compose run --rm api python manage.py check --deploy
docker compose run --rm api python manage.py migrate --plan
```

Review the migration plan and take a verified database backup before applying schema changes. Then apply migrations as a controlled release step:

```bash
docker compose run --rm api python manage.py migrate --noinput
docker compose up -d
docker compose ps
docker compose logs --tail=100 api web
```

Migrations are intentionally not run automatically by the API container on every restart. This avoids multiple application replicas racing to modify the schema and makes schema changes an explicit release operation.

Verify the public HTTPS health endpoint:

```bash
curl --fail https://YOUR_HOSTNAME/api/health/
```

Also verify sign-in, CSRF protection, password reset email delivery, role permissions, private resource download authorization, static assets and admin access using test accounts.

## Backup and restore

Back up PostgreSQL before every schema release and on a scheduled basis. Store encrypted backups off-host with access controls and a retention policy.

Example logical backup:

```bash
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > zimedu-$(date +%F-%H%M).sql
```

The private media volume must be backed up separately. A database-only backup is incomplete because resource metadata may reference uploaded files.

Restore into a separate recovery environment first:

```bash
cat zimedu-backup.sql | docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'
```

Restore the matching private-media backup as well, then verify record counts, file availability, login and authorised downloads. Do not test a restore against the only production copy.

## Operational safeguards

- Restrict host and database access; do not publish port 5432.
- Terminate TLS at a trusted proxy, enforce HTTPS and ensure the proxy overwrites forwarded-protocol headers rather than trusting client-supplied values.
- Keep `DJANGO_ALLOWED_HOSTS`, CORS and CSRF origins narrow.
- Rotate credentials through the deployment secret manager; never store production values in GitHub source files or frontend build arguments.
- Monitor container health, application errors, database capacity, disk usage and backup completion.
- Apply OS, base-image and Python/Node dependency security updates regularly.
- Use a non-root application user in the API image and keep private media inaccessible as static public content.
- Run accessibility, load, tenant-isolation and security tests before public launch.

## Current limitations

This repository does not yet include a managed secret store, automated deployment pipeline, centralised metrics/logging, alert routing, scheduled backup orchestration or a completed restore drill. Configure and test these in the target hosting environment before describing the platform as production-ready.
