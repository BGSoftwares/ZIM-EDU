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

## Payment and accounting safety

No payment gateway has been connected yet. Do not mark an invoice paid based on a browser redirect, client request, screenshot or user-supplied transaction reference. A future provider integration must verify webhook signatures or query the provider server-to-server, enforce idempotency, match amount and currency to the invoice, and only then atomically record a successful payment and mark the invoice paid. Provider credentials must remain in backend environment secrets and must never use a `VITE_*` variable.

The current phase does not yet enforce plan feature entitlements at each learning-resource or assessment endpoint, generate downloadable receipts, calculate taxes, prorate plan changes, or maintain the school partnership allocation ledger. These remain explicit follow-up work; do not represent them as implemented.
