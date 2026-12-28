# Platform security governance — Phase 7

## Platform administrator MFA policy

Set `ZIMEDU_REQUIRE_PLATFORM_ADMIN_MFA=true` in the Django backend to require MFA for platform administrators. The setting defaults to `false` for a safe rollout. When enabled, password sign-in remains available to an administrator who has not enrolled, so they can reach the MFA setup screen; the default authenticated permission blocks protected application APIs until MFA is enabled. MFA status, setup and confirmation endpoints remain available for enrollment. Do not remove these enrollment exceptions.

Roll out in stages: notify administrators, verify that each has a working authenticator and stored recovery codes, then enable the policy. Keep a tested primary-superuser recovery process.

## Administrator-assisted reset

Only the primary Django superuser can reset another platform administrator's MFA. The action requires the target username and a reason, clears encrypted and pending authenticator material plus recovery-code hashes, and writes an audit event containing actor, target, timestamp, source IP and reason. The operator cannot view or retrieve the target's secret or recovery codes. The target must enrol a new authenticator. Resetting an account is not a way to bypass password or school approval checks.

## Audit and suspicious sign-in activity

The platform security endpoint returns the latest 100 authentication audit events from the previous 30 days and groups failed sign-ins by source IP over a rolling 15-minute window. Five or more recorded failures from one IP are surfaced for review. This is a triage signal, not proof of malicious activity; shared networks and NAT can produce false positives. Events intentionally exclude passwords, TOTP values, recovery codes, session identifiers and signed challenge tokens.

## Deployment

1. Deploy code and apply `python manage.py migrate`.
2. Ensure the existing backend-only `ZIMEDU_MFA_ENCRYPTION_KEY` is stable and backed up.
3. Verify the primary superuser has MFA enabled and recovery codes stored securely.
4. Verify all platform administrators can enrol and sign in with MFA before setting `ZIMEDU_REQUIRE_PLATFORM_ADMIN_MFA=true`.
5. Review the platform audit view and test the reset process in a controlled environment.
6. Keep all secrets in backend environment configuration; never use `VITE_` variables for secrets.
