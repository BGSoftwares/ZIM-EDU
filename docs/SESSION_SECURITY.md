# Authenticated session security

ZIM EDU uses Django server-side sessions and CSRF-protected browser requests. The session lifecycle middleware adds two independent limits to authenticated sessions:

- **Idle timeout:** 30 minutes without an authenticated request by default.
- **Absolute lifetime:** 12 hours from the start of the authenticated session, even if activity continues.

Both limits are configurable through backend environment variables:

- `ZIMEDU_SESSION_IDLE_TIMEOUT` — seconds; default `1800`.
- `ZIMEDU_SESSION_ABSOLUTE_TIMEOUT` — seconds; default `43200`.
- `SESSION_COOKIE_AGE` — seconds; default `43200`.

The middleware is placed after Django authentication middleware so it can identify the session user. Expired sessions are flushed and the current request is treated as anonymous. Active sessions refresh their idle timestamp; they cannot extend the absolute lifetime.

## Operational guidance

1. Keep the session cookie HTTP-only and secure in production.
2. Use HTTPS end-to-end and retain CSRF protection for state-changing requests.
3. Use a shared, protected Django session store for multi-worker deployments.
4. Revoke a user's other sessions after a password reset by relying on Django's password-derived session authentication hash.
5. Review timeout values against school device-sharing patterns; shared computer labs may warrant shorter idle timeouts.
6. Do not store passwords, reset tokens, or authentication secrets in session metadata.

This is session lifecycle hardening, not multi-factor authentication. MFA and email ownership verification remain separate rollout work.
