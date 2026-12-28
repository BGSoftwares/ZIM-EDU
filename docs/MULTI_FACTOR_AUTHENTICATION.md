# Multi-factor authentication (MFA)

## Available controls

- Time-based one-time passwords (TOTP) from authenticator apps.
- Six-digit TOTP verification with a one-step clock tolerance.
- Ten one-time recovery codes generated when MFA is enabled.
- Recovery codes are stored as Django password hashes and consumed atomically.
- Login uses a signed, five-minute, single-use MFA challenge stored by token hash. A Django session is not created until the second factor succeeds.
- Incomplete authenticator enrollment expires after ten minutes; old challenge records are pruned opportunistically during new MFA logins.
- MFA setup and disable operations require an authenticated session. Disabling MFA also requires the current password and a valid TOTP or unused recovery code.
- MFA events are written to the account audit log.

## Secret protection

Authenticator secrets are encrypted at rest using AES-GCM. Set a dedicated, high-entropy backend environment variable:

- `ZIMEDU_MFA_ENCRYPTION_KEY`

If it is not supplied, the application derives the encryption key from Django's `DJANGO_SECRET_KEY`. Prefer a dedicated key in production. Keep it outside source control and frontend build variables. Back it up securely: losing or rotating this key without a planned re-encryption procedure makes existing authenticator secrets unreadable and users will need an administrator-assisted MFA reset.

Recovery codes are returned only once after successful enrollment. The server stores only password hashes, not the original recovery codes.

## User setup

1. Sign in to ZIM EDU.
2. Open the Multi-factor authentication section in the account workspace.
3. Choose **Set up authenticator app**.
4. Add the displayed setup key to an authenticator app as a time-based code account (issuer: ZIM EDU).
5. Enter the current six-digit code to confirm.
6. Save the ten recovery codes in a secure offline location.

At the next sign-in, enter the authenticator code. An unused recovery code can be used instead if the authenticator is unavailable.

## Deployment

1. Install backend dependencies from `backend/requirements.txt` (`pyotp` and `cryptography` are required).
2. Configure `ZIMEDU_MFA_ENCRYPTION_KEY` as a stable server-side secret.
3. Apply migrations: `python manage.py migrate`.
4. Keep server clocks synchronised using NTP; TOTP depends on accurate time.
5. Test enrollment, TOTP login, recovery-code login, recovery-code replay rejection, expired setup, expired/replayed challenges, password-change invalidation, disable, and session invalidation after logout.
6. Do not expose the encryption key, raw TOTP secret after setup, recovery-code hashes, or challenge-signing material in frontend environment variables or logs.

MFA is optional at this stage. Users without MFA enabled continue to use the existing verified-email and password sign-in flow. Platform-wide mandatory MFA policy and administrator-managed recovery are separate future controls.
