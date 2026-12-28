# School fees and learner payment reconciliation

Phase 22 introduces a separate learner-fee ledger. It does not reuse ZIM EDU platform subscription invoices, which remain dedicated to school subscription billing.

## Workflow
1. A school administrator creates a fee schedule for a school-owned academic year, term and class. Each charge has a description, amount and currency.
2. The administrator generates invoices for active learners in the selected class. Generation is idempotent and existing learner/term invoices are not duplicated.
3. A learner or explicitly linked parent views the invoice and submits a payment method, amount and transaction reference.
4. A school administrator or finance officer reviews the pending submission. Verification checks the remaining invoice balance and records the reviewer and timestamp.
5. A verified payment updates the invoice balance and automatically creates an immutable learner-fees income entry in the school cashbook in the same database transaction.
6. A receipt is available only when verified payment evidence exists.

## API
- `GET/POST /api/schools/billing/fees/schedules/` — school finance schedule list and school-admin creation.
- `GET/POST /api/schools/billing/fees/invoices/` — role-scoped invoice listing and school-admin batch generation.
- `POST /api/schools/billing/fees/invoices/{id}/payments/` — learner/linked-parent payment submission.
- `GET /api/schools/billing/fees/payments/pending/` — school finance pending queue.
- `POST /api/schools/billing/fees/payments/{id}/review/` — finance verification or rejection.
- `GET /api/schools/billing/fees/invoices/{id}/receipt/` — private printable receipt for verified payments.
- `GET /api/schools/billing/fees/reports/` — invoice-level and currency-separated balances.

## Controls
- School identity comes from the authenticated account; client-supplied school IDs are not trusted.
- Parent visibility and payment submission require an explicit parent–learner link.
- Student access is restricted to the student's own invoice.
- Payment references are unique; amounts must be positive and cannot exceed the remaining balance after pending submissions.
- Verification locks the payment and invoice and creates the cashbook income record atomically.
- Cashbook entries are immutable; no frontend secrets or payment credentials are introduced.

Manual reference verification is supported. Automated EcoCash/Paynow calls, bank statement imports, SMS reminders and installments remain future integration work.
