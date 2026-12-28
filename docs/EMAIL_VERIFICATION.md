# Email ownership verification

## Behaviour

- New public school registrations create an administrator account with `email_verified=False` and `is_active=False`.
- New school members created by a school administrator are active according to the existing school workflow, but cannot sign in until their email address is verified.
- Login checks email ownership before creating a session.
- Verification links use Django's signed, timestamped payloads. They are valid for 24 hours and are bound to both the user ID and the current email address.
- Confirmation is idempotent; replaying a valid link does not create another account or change school approval.
- Resend responses do not disclose whether an email address belongs to an account and are rate-limited.
- Verifying an email never activates an inactive user or approves a school. Platform approval and school status remain separate controls.

## Existing accounts and rollout

The migration adds `email_verified` with a default of `True` so existing accounts retain access during rollout. New registration/member creation paths explicitly set it to `False`. Review this compatibility choice before changing the default for any future bulk-import workflow.

## Email delivery configuration

Configure the backend only:

- `EMAIL_BACKEND`
- `EMAIL_HOST`
- `EMAIL_PORT`
- `EMAIL_USE_TLS`
- `EMAIL_HOST_USER`
- `EMAIL_HOST_PASSWORD`
- `DEFAULT_FROM_EMAIL`
- `FRONTEND_BASE_URL`

In production, use a trusted HTTPS frontend origin and a real SMTP provider. Keep SMTP credentials and Django signing secrets in the server environment; never add them to Vite variables or frontend source. Development may use Django's console email backend.

## Operational checks

1. Apply migrations with `python manage.py migrate`.
2. Configure SMTP and verify delivery to addresses outside the organisation.
3. Confirm the frontend origin in `FRONTEND_BASE_URL` matches the deployed application.
4. Test expired, altered, and replayed links; test resend throttling.
5. Confirm a verified school administrator still cannot sign in until the platform approves the school.
6. Confirm suspending/rejecting a school continues to disable its members regardless of verification status.

MFA and recovery-code support are deliberately separate follow-up work; email verification is not a second factor.
