# Security hardening notes

## Changes in this phase

- Add explicit browser security response policies: content-type sniffing protection, frame denial, a restrictive referrer policy and a compatible cross-origin opener policy.
- Enable one-year HSTS by default when Django is running with `DEBUG=false`. Subdomain coverage and preload remain opt-in because they can affect every hostname under the domain.
- Keep AI resource-indexing diagnostics on the server. Learner-facing resource catalogue responses contain only learning-resource fields needed by the application.
- Add regression tests for security response headers, HTTPS HSTS behavior and learner API response minimisation.

## Deployment requirements

Before production release:

1. Confirm every hostname covered by HSTS is HTTPS-ready before enabling `SECURE_HSTS_INCLUDE_SUBDOMAINS` or `SECURE_HSTS_PRELOAD`.
2. Set `DJANGO_DEBUG=false`, a unique secret key, explicit allowed hosts, exact CORS origins and CSRF trusted origins.
3. Terminate TLS correctly at the trusted reverse proxy and verify Django sees secure requests.
4. Use a private persistent media store; do not expose the upload directory as a public static/media path.
5. Run the Django deployment checks, migration checks, complete test suite and frontend production build.
6. Verify tenant isolation with at least two real test schools and each supported role.
7. Scan dependencies and repository history for leaked credentials before release.

## Scope and limitations

These changes are defence-in-depth improvements, not a certification or complete penetration test. HSTS settings are deployment-sensitive. The application still requires a configured production environment, backup/restore drill, monitoring and external security review before it should be considered production-ready.
