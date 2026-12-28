# ZIM EDU password recovery

## Flow
1. The user submits their account email to `POST /api/auth/password-reset/request/`.
2. The API always returns the same generic response so callers cannot determine whether an account exists.
3. For an active account in an approved school, Django sends a single-use token link to the registered email address.
4. The token is signed using Django's password-reset token generator and expires after three hours.
5. The frontend receives the token in the URL fragment (not the query string), reads it, and removes it from the visible browser address.
6. The user submits a new password to `POST /api/auth/password-reset/confirm/`. Password validators are applied, the password is changed, and the reset token becomes invalid.

Requests and confirmations are rate-limited. Successful resets are recorded in the account audit log. Password changes invalidate other existing sessions through Django's session authentication hash.

## Email configuration
Development defaults to Django's console email backend. Production defaults to SMTP and must provide `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` and `FRONTEND_BASE_URL` as environment variables. Keep mail credentials on the backend only; never expose them through `VITE_*` variables.

The generic API response is returned even if delivery fails, to avoid revealing account existence. Production operations must monitor backend email-delivery errors and configure a verified sender domain.

## Not yet implemented
This flow resets passwords but does not verify email ownership during school registration or account creation. Email verification remains a separate milestone.
