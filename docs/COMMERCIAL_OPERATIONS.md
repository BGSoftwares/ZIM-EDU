# ZIM EDU commercial operations

## Current capabilities

- Platform administrators can create and maintain subscription plans through the authenticated billing API.
- Plans carry a currency, monthly/annual interval, optional learner cap and a JSON feature catalogue.
- Platform administrators can assign a plan to an approved school. A database constraint prevents more than one current subscription (trialing, active or past due) for a school.
- School administrators can view their own school's subscription history and invoices. They cannot view another school's commercial records or administer plans.
- Platform administrators can issue invoices. The API calculates the invoice total from the validated subtotal and tax rather than trusting a client-supplied total.
- Payment records are retained as a provider-verification record and are read-only through the current API.

## API

All endpoints require an authenticated session and the existing CSRF protection.

| Method | Endpoint | Access |
|---|---|---|
| GET | `/api/schools/billing/plans/` | Authenticated users; active plans only |
| POST | `/api/schools/billing/plans/` | Platform administrator |
| GET | `/api/schools/billing/subscriptions/` | School administrator sees own school; platform administrator supplies `?school=<id>` |
| POST | `/api/schools/billing/subscriptions/` | Platform administrator assigns a plan to an approved school |
| GET | `/api/schools/billing/invoices/` | School administrator sees own school; platform administrator supplies `?school=<id>` |
| POST | `/api/schools/billing/invoices/` | Platform administrator issues an invoice |
| GET | `/api/schools/billing/invoices/<id>/payments/` | Owning school administrator or platform administrator |
| GET | `/api/schools/billing/ecocash/instructions/` | Approved school member; returns the configured recipient and steps |
| POST | `/api/schools/billing/invoices/<id>/payments/` | Owning school administrator submits a transaction reference |
| GET | `/api/schools/billing/payments/pending/` | Platform administrator payment review queue |
| POST | `/api/schools/billing/payments/<id>/verify/` | Platform administrator verifies or rejects a submitted payment |

## Payment and accounting safety

No payment gateway has been connected yet. Do not mark an invoice paid based on a browser redirect, client request, screenshot or user-supplied transaction reference. A future provider integration must verify webhook signatures or query the provider server-to-server, enforce idempotency, match amount and currency to the invoice, and only then atomically record a successful payment and mark the invoice paid. Provider credentials must remain in backend environment secrets and must never use a `VITE_*` variable.

The current phase does not yet enforce plan feature entitlements at each learning-resource or assessment endpoint, generate downloadable receipts, calculate taxes, prorate plan changes, or maintain the school partnership allocation ledger. These remain explicit follow-up work; do not represent them as implemented.


## Entitlement enforcement and receipts

- `GET /api/schools/billing/entitlements/` returns the signed-in user's own school's current plan, feature catalogue and learner limit.
- Resource uploads require the `resources` feature when enforcement is enabled. Assessment question and assessment creation require `assessments`. Creating student accounts also requires an active/trial subscription and is blocked when the plan's `max_students` cap has been reached. The learner count is calculated server-side from the school's student accounts.
- Set backend-only `BILLING_ENFORCEMENT_ENABLED=true` only after assigning plans to existing schools and validating their feature catalogues. It defaults to false to avoid unexpectedly blocking existing schools during rollout.
- When enabled, a missing current active/trial subscription returns HTTP 402; a feature explicitly excluded by the plan returns HTTP 403. An empty feature list is treated as an unrestricted plan catalogue.
- `GET /api/schools/billing/invoices/<id>/receipt/` returns a private, printable receipt only for a paid invoice with at least one successful payment record carrying a server-side verification timestamp. The page can be printed or saved as PDF by the user. It is not a substitute for a provider integration.
- The receipt endpoint is school-scoped and sends `Cache-Control: private, no-store`.

The entitlement switch is a backend setting, not a Vite variable. Do not put it, provider credentials, signing keys or webhook secrets in frontend environment variables.


## EcoCash manual payments

- ZIM EDU displays the configured EcoCash recipient number `0784654328` through an authenticated backend endpoint. The number is a public payment destination, not a credential. Override it using the backend environment variable `ECOCASH_RECEIVER_NUMBER` if the receiving line changes.
- School administrators can submit the EcoCash transaction reference against an issued invoice. The server derives the amount and currency from the invoice; the browser cannot set a payment amount or mark an invoice paid.
- A submission remains pending. A platform administrator must compare the reference against the EcoCash account statement and then use the platform dashboard payment-verification queue or protected verification endpoint. Verification records the reviewing administrator and timestamp and marks the invoice paid atomically.
- A submitted SMS/reference alone is not proof of cleared funds. Do not issue a receipt or activate a paid subscription before manual verification.
- This is a manual transfer workflow, not an EcoCash API integration. Do not describe it as automatic confirmation.


## Finance reporting and subscription renewal monitoring (Phase 13)

The read-only finance report is available at `GET /api/schools/billing/reports/finance/`. Platform administrators can optionally filter by `?school=<school-id>`; school administrators are always restricted to their own school. Optional `from=YYYY-MM-DD` and `to=YYYY-MM-DD` filters apply to invoice and payment creation dates. The response groups invoice and payment totals by currency; it also includes recent payment activity (including verifier identity) and outstanding invoices. Amounts in different currencies are never combined.

The platform-only renewal watchlist is available at `GET /api/schools/billing/subscriptions/renewal-watch/?days=30`. The window is limited to 1–90 days and includes active, trialing and past-due subscriptions with an end date in the selected window. Already expired subscriptions are flagged. This endpoint is deliberately read-only: it does not silently renew, extend or change subscription status. Renewal communication and scheduled expiry processing require an explicitly configured notification provider and operational scheduler.

The finance report is an operational reconciliation aid, not a bank statement or audited accounting ledger. A payment counts as received only when its server-side payment record is in the succeeded state. Pending references are displayed separately and must not be treated as revenue received.


## Subscription notifications and renewal reminders (Phase 14)

School administrators receive in-app notices for subscription renewal milestones and expiry. The notification inbox is available at `GET /api/schools/billing/notifications/`; each user can mark only their own notice as read with `POST /api/schools/billing/notifications/<id>/read/`. The API requires an active account linked to an approved school and enforces user-level ownership.

Run `python manage.py send_subscription_notifications` once daily. The command creates reminders for subscriptions ending within 30 days, with separate 30-day, 7-day and 1-day stages, and an expiry notice after the end date. A unique idempotency key per subscription, reminder stage and recipient prevents duplicate in-app notices. Failed email deliveries can be retried by a later command run; successful deliveries are not resent. Use `--dry-run` to preview recipients without creating notifications or sending email.

In-app notifications are enabled by running the command and do not depend on an email provider. Email delivery is disabled by default. To enable it, configure the backend SMTP variables (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, and `DEFAULT_FROM_EMAIL`), test delivery, then set backend-only `ZIMEDU_BILLING_EMAIL_NOTIFICATIONS_ENABLED=true`. The setting must never be exposed as a frontend `VITE_*` variable. Email is sent only to active school administrator accounts with verified email addresses.

Example host cron entry (adjust the deployment path and virtual-environment path):
```cron
CRON_TZ=Africa/Harare
0 6 * * * cd /opt/zim-edu/backend && /opt/zim-edu/venv/bin/python manage.py send_subscription_notifications >> /var/log/zimedu-billing-reminders.log 2>&1
```

These are reminders only. The command does not change subscription status, create invoices, charge a payment method or automatically renew a plan. Renewal must still be arranged and verified through the platform's approved billing process. Configure and monitor the host scheduler as part of deployment; the repository does not assume a cron daemon is running inside the web containers.


## School partnership agreements and revenue allocation ledger (Phase 15)

Platform administrators configure an explicit partnership agreement for an approved school using `POST /api/schools/billing/partnerships/agreements/`. The agreement records the partner name, share percentage, effective start/end dates and optional reference/notes. The percentage must be between 0 and 100; no default share is assumed. Only one agreement may be active for a school at a time. Agreement creation is platform-admin only.

A verified payment is allocated explicitly using `POST /api/schools/billing/partnerships/allocations/` with its payment record ID. The server requires a successful payment with a verification timestamp and a partnership agreement covering that verification date. It calculates the partner share using decimal arithmetic and assigns the exact remainder to the platform; the two amounts must reconcile to the gross payment in the database. A payment can have only one allocation. Pending, failed, rejected or unverified payments cannot be allocated.

`GET /api/schools/billing/partnerships/agreements/` is platform-admin only. `GET /api/schools/billing/partnerships/allocations/` is available to platform administrators (optionally filtered by school) and to a school administrator for that administrator's own school only. Allocation records are immutable through the model/API and read-only in Django admin. This ledger records the agreed revenue split; it does not initiate partner payouts, bank transfers, tax deductions or statutory accounting entries. Those require separate approval and payment workflows.


## Partner payout management (Phase 16)

The platform payout ledger calculates each partner's payable balance per currency from Phase 15 revenue allocations. Paid payouts reduce the outstanding balance; requested and approved payouts reserve funds so the same balance cannot be requested twice. Rejected requests release their reservation. Partner name matching is case-insensitive to prevent duplicate balance buckets caused only by letter casing.

Platform administrators can create payout requests using `POST /api/schools/billing/partner-payouts/`. Requests require a positive amount, a three-letter currency, a payout method and an optional non-sensitive destination label. Never enter full wallet numbers, bank account numbers, PINs, passwords or credentials in the destination label. The API rejects requests above the available unreserved balance.

A different platform administrator must approve a request using `POST /api/schools/billing/partner-payouts/<id>/approve/`. A separate administrator must record completion using `POST /api/schools/billing/partner-payouts/<id>/paid/` with an external payment reference. The application records a payment reference; it does not send money or verify a provider transaction automatically. Requests can be rejected with a reason. All state transitions append immutable audit events with actor and timestamp. Payout and event records are read-only in Django admin.

`GET /api/schools/billing/partner-payouts/` returns balances and payout history for platform administrators only. `GET /api/schools/billing/partner-payouts/statement/` downloads a CSV statement; optional `from` and `to` filters use `YYYY-MM-DD`. The platform dashboard provides payout requests, approval actions, completion recording, balances and statement export. School administrators cannot view or initiate platform partner payouts.


## School cashbook and operational accounting (Phase 17)

School administrators and finance officers can record school-level income and operating expenses through `/api/schools/billing/cashbook/`. Records belong to the authenticated user's approved school; a client-supplied school identifier is never used to grant access. Platform administrators have read-only oversight and can optionally filter by `?school=<school-id>`. Students, parents, teachers and content managers cannot access the cashbook.

Each entry records its direction, category, positive amount, three-letter currency, transaction date, optional unique school reference, description and recording user. Amounts are summarised separately for each currency. Date, direction and currency filters are supported. The CSV export is available at `/api/schools/billing/cashbook/export/` and is private/no-store.

Cashbook records are immutable and cannot be edited or deleted. To correct an entry, record an exact-value reversal with the opposite direction and same currency; an original entry can be reversed only once. The cashbook is a school operations record and does not replace bank-statement reconciliation, audited financial statements, statutory tax calculations, payroll, procurement controls or period-close approval. Those controls require accounting-policy review before production use.

This school cashbook is separate from platform subscription revenue, partnership allocations and partner payouts. It does not treat unverified EcoCash references as school income or as platform revenue.
