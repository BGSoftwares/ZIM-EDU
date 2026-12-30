# ZIM EDU implementation roadmap

## Milestone 0 — Repository foundation
- [x] Repository documentation and development principles.
- [x] Django API scaffold and health endpoint.
- [x] React/TypeScript responsive landing page.
- [x] CI checks for backend and frontend.

## Milestone 1 — Identity and tenancy
- [x] Custom user model and role model.
- [x] School registration with pending approval lifecycle.
- [x] Platform administrator school approval, suspension and rejection.
- [x] HttpOnly session login, logout, current-user profile and password change.
- [x] School-scoped member creation and listing.
- [x] Initial school membership isolation tests.
- [x] Audit events for school lifecycle and member creation.
- [x] Password reset through expiring email tokens and secure confirmation.
- [x] Email verification for newly created accounts.
- [x] MFA enrollment and challenge flows for privileged users.
- [ ] Complete object-level tenant policy for future finance and any newly introduced models. (Phase 25 hardening in progress.)

## Milestone 2 — Academic configuration
- [x] School-scoped academic years and terms.
- [x] ZIMSEC, Cambridge and other curriculum pathways, education levels and grades/forms.
- [x] Subjects, topics and learning objectives.
- [x] Class groups, student enrolments, teacher allocations and parent–student links.
- [x] Tenant-scoped API permissions, relationship validation and academic configuration tests.

## Milestone 3 — Learning resources
- [x] School-scoped resource metadata, private file upload workflow and moderation queue.
- [x] Textbooks, notes, authorised past papers and marking guides as moderated resource categories.
- [x] Authenticated downloads with school, class-enrolment and linked-parent access checks.
- [ ] Video playback, interactive flashcards and worked-example experiences.
- [ ] Fine-grained download entitlements, resumable downloads and low-bandwidth optimisation.

## Milestone 4 — Assessments and analytics
- [x] School-scoped question bank and assessment builder.
- [x] Automatic objective marking and teacher-marked written responses.
- [x] Role-scoped learner progress, subject/class summaries and pass-rate analytics.
- [x] Parent access to linked learner assessment result summaries.

## Milestone 5 — AI learning assistant
- [x] Provider abstraction and secure backend-only key management.
- [x] Approved PDF/DOCX/PPTX resource ingestion and school-scoped retrieval.
- [x] Source-aware tutoring, citation visibility and prompt-injection safeguards.
- [x] Generated practice questions clearly labelled as AI-created.

## Milestone 6 — Commercial operations
- [x] Configurable subscription plans with currency, billing interval, student limit and feature metadata.
- [x] Manual EcoCash payment instructions and school-admin transaction-reference submission.
- [x] Platform-admin verification workflow with audit identity/timestamp and atomic invoice settlement.
- [ ] Automated EcoCash/Paynow provider API or webhook integration.
- [x] School subscriptions with one-current-subscription enforcement and school-scoped visibility.
- [x] Invoice issuance with server-calculated totals and school-scoped visibility.
- [x] Printable receipts gated by verified payment records and school ownership.
- [x] Configurable feature entitlement checks for resource and assessment creation (opt-in rollout switch).
- [x] Learner-cap enforcement on school student-account creation.
- [x] School administrator billing dashboard for plan details and invoice history.
- [x] Auditable school partnership agreements and verified-payment revenue allocation ledger.
- [x] Platform-admin agreement setup and allocation controls; school-admin read-only, tenant-scoped ledger view.
- [x] Immutable, idempotent allocation records with database reconciliation constraints and audit identity.

## Milestone 7 — Production readiness
- [x] Container build definitions and a Docker Compose deployment baseline for PostgreSQL, Django/Gunicorn and the React/Nginx frontend.
- [x] Deployment, migration, private-media and backup/restore runbook documentation.
- [ ] CI/CD, automated backup scheduling and restore drill.
- [ ] Database backups and restore drill.
- [ ] Security, accessibility and performance testing.
- [ ] Monitoring and alerting.
- [x] Operational release and incident-response documentation.
- [x] Database-aware readiness endpoint with safe failure responses and tests.

## Definition of done
A feature is complete only when backend authorization, validation, tests, frontend integration, error states and documentation are in place. Mock data and visual placeholders do not count as production functionality.


## Phase 13 — Finance management and renewal monitoring
- [x] Read-only financial summaries grouped by currency, with invoice balances and payment reconciliation totals.
- [x] Recent payment activity with verifier identity and outstanding-invoice reporting.
- [x] Platform-only subscription renewal/expiry watchlist with configurable 1–90 day window.
- [x] School-admin finance report restricted to the authenticated school.
- [x] API authorization, date validation, reconciliation and renewal-monitoring tests.
- [x] Platform finance dashboard integrated with reporting, outstanding invoices, payment activity and renewal watchlist.
- [ ] Scheduled renewal notifications (requires configured email/SMS provider and scheduler).
- [ ] Automated subscription renewal processing (requires explicit payment-provider integration and customer consent).


## Phase 14 — Subscription notifications and renewal reminders
- [x] Persistent, user-scoped in-app billing notifications for school administrators.
- [x] 30-day, 7-day, 1-day and post-expiry reminder stages.
- [x] Idempotent daily management command with dry-run support and safe email retry behavior.
- [x] Optional SMTP delivery, disabled by default and controlled by a backend-only setting.
- [x] School-admin notification inbox with unread count and mark-as-read action.
- [x] Read-only platform admin audit view for notification delivery records.
- [x] API authorization, notification ownership, deduplication and email-delivery tests.
- [ ] Configure and monitor the daily host scheduler in each production deployment.
- [ ] Automated subscription charging/renewal (requires an approved payment provider and explicit customer consent).


## Phase 16 — Advanced financial management and partner payout tracking
- [x] Partner payout balances calculated from immutable revenue allocations, less paid and reserved payouts, grouped by currency.
- [x] Payout request workflow with balance checks and reservation of available funds.
- [x] Independent platform-admin approval and separate completion recording with an external payment reference.
- [x] Rejection reasons, release of reserved balances, and immutable payout audit events.
- [x] Platform-only payout API, read-only administrative audit, payout history dashboard and CSV financial statement export.
- [ ] Automated bank/EcoCash transfers (requires provider integration, credentials, compliance checks and explicit authorization).


## Phase 17 — School accounting and cashbook
- [x] School-scoped income and operating-expense cashbook entries.
- [x] School administrator and finance-officer write access; platform-admin read-only oversight.
- [x] Currency-separated income, expense and net summaries; no cross-currency aggregation.
- [x] Immutable entries with exact-value reversal records instead of edits or deletion.
- [x] Duplicate reference protection, date/direction/currency filters and private CSV export.
- [x] Finance-officer dashboard and school-admin cashbook panel.
- [x] Regression coverage for tenant isolation, role restrictions, duplicate references, reversals and currency separation.
- [ ] Production accountant review, statutory tax treatment, bank reconciliation and period-close controls.


## Phase 18 — Academic administration, timetables and attendance
- [x] School-scoped weekly timetable entries with teacher/class overlap checks and allocated-subject validation.
- [x] Timetable views for school administrators, teachers, enrolled learners and linked parents.
- [x] School administrator timetable creation/removal with audit events.
- [x] Daily/period attendance registers with present, absent, late and excused statuses.
- [x] Teacher attendance access restricted to allocated classes; administrators can manage school registers.
- [x] Every active learner must receive a status before a register is saved; resubmission updates the existing register.
- [x] Student and linked-parent attendance views expose only the relevant learner records.
- [x] Read-only Django admin audit views and regression tests for role permissions, privacy and tenant isolation.
- [ ] Bulk learner promotion, transfer and class rollover workflow.
- [ ] Configurable school bell schedules, room capacity and public-holiday calendar.
- [ ] Report-card publishing, headmaster comments and signed academic transcript workflows.


## Phase 19 — Learner promotion and class transfers
- [x] School-admin-only roster preview for active learners in a school-owned class.
- [x] Batch promotion into a later academic year and higher grade, with effective-date validation.
- [x] Same-year class transfer workflow.
- [x] Preserve completed/withdrawn source enrolments and create new active target enrolments transactionally.
- [x] Enforce target class capacity, duplicate checks, school isolation and all-or-nothing batch processing.
- [x] Audit successful transitions and integrate a school administrator dashboard panel.
- [x] Regression tests for authorization, invalid learners, capacity, academic-year rules and tenant isolation.
- [ ] Graduation/repeat-year decision support and report-card publishing remain separate workflows.


## Phase 20 — Report cards, headmaster comments and results publishing
- [x] Generate idempotent draft report cards for active learners by class and term.
- [x] Teacher subject-mark entry restricted to allocated subjects and classes.
- [x] Validate marks, maximum marks, school ownership, curriculum and active enrolment.
- [x] School-admin review, headmaster comments and controlled publication with audit trail.
- [x] Students and explicitly linked parents can view published report cards only.
- [x] Role-aware report-card panels integrated into school admin, teacher, student and parent dashboards.
- [x] Regression tests for draft generation, marks validation, publication locks and learner/parent privacy.
- [ ] School-configurable grading bands, weighted assessment aggregation, printable PDF report-card templates and digitally signed transcripts.


## Phase 21 — Configurable grading, printable report cards and performance analytics
- [x] School-scoped grading scales with configurable percentage bands, pass flags and a default scale.
- [x] Validate percentage bounds and reject duplicate labels and overlapping ranges.
- [x] Authenticated print-ready report card view with school tenant checks and learner/parent publication privacy.
- [x] Print layout supports browser Print / Save as PDF.
- [x] Published class-level performance summaries for school administrators and allocated teachers.
- [x] School administrator grading and analytics workspace.
- [ ] Digitally signed transcripts and weighted multi-assessment aggregation remain future work.


## Phase 22 — School fees, learner invoicing and payment reconciliation
- [x] School-scoped fee schedules by academic year, term and class, with configurable currency and itemised charges.
- [x] Idempotent invoice generation for active class enrolments, with invoice line snapshots and due dates.
- [x] Student and explicitly linked-parent access to learner fee invoices.
- [x] Partial payments and payment-reference submissions for EcoCash, bank transfer and cash.
- [x] School administrator / finance officer verification and rejection workflow with amount, balance and duplicate-reference controls.
- [x] Verified learner payments automatically post immutable income entries to the school cashbook in the same database transaction.
- [x] Learner receipts gated by verified payments and private/no-store response headers.
- [x] Currency-separated fee balance reporting and finance dashboards for school administrators and finance officers.
- [x] Parent and student fee views with payment-reference submission.
- [x] Audit events and regression tests for idempotency, role permissions, learner privacy, duplicate references and cashbook reconciliation.
- [ ] Automated EcoCash/Paynow APIs, bank statement imports, SMS reminders and configurable installment plans require provider/operational integration.


## Phase 23 — Weighted assessment aggregation and digitally signed transcripts
- [x] School/class/term/subject-specific assessment category weights with exact 100% validation.
- [x] Aggregate marked assessment attempts by category and configured weight into draft report-card subject results.
- [x] Ignore unmarked attempts and normalize over configured categories that have marked results.
- [x] Restrict weight configuration to school administrators and aggregation to allocated teachers / administrators.
- [x] HMAC-SHA256 transcript signing for published report cards using the server-side Django secret key.
- [x] Immutable signature records, payload hashing, verification endpoint and tamper detection.
- [x] Student, explicitly linked parent, allocated teacher and school administrator signature verification access.
- [x] Audit events and regression tests for weighting, role restrictions, signing and integrity verification.
- [ ] Independent legal acceptance, external certificate authority, key rotation policy and printed QR verification require operational governance.


## Phase 24 — Graduation and repeat-year learner progression
- [x] School-admin-only progression roster preview with curriculum-aware final-grade detection.
- [x] Batch graduation decisions restricted to the highest configured grade in the learner's curriculum.
- [x] Batch repeat-year decisions into a later academic year and the same grade.
- [x] Atomic decision processing, target-class capacity validation and school tenant isolation.
- [x] Preserve completed source enrolments and create new active enrolments for repeat-year learners.
- [x] Persist decision type, effective date, reason and decision-making administrator for auditability.
- [x] Integrate the progression workspace into the school administrator dashboard.
- [x] Regression tests for graduation eligibility, repeat-year enrolment, role restrictions and duplicate decisions.
- [ ] School policy approval, official examination-result validation and learner/parent communication templates remain operational requirements.


## Phase 25 — Security and tenant-isolation hardening
- [ ] Audit every API queryset, object lookup, serializer relationship and file operation for school ownership.
- [x] Reject nested cross-school academic foreign-key chains during academic record create/update validation.
- [x] Add regression coverage for a tenant-local academic record referencing another school's curriculum.
- [x] Extend cross-tenant regression coverage to assessments, report cards, fees and cashbook (including foreign-school finance review, receipt access and cross-school fee schedule references).
- [x] Extend cross-tenant regression coverage to billing and progression (subscription/invoice query-scope tampering, foreign-invoice payment submission, and foreign-class progression attempts).
- [x] Add explicit cross-school AI tutor retrieval regression coverage.
- [x] Add shared role-specific MFA enforcement gates to default, approved-school-member and school-object permissions, with regression tests for school administrators, finance officers and content managers (deployment enforcement remains opt-in pending enrollment).
- [ ] Review upload/download storage isolation, secret handling, security headers and throttling.
- [ ] Complete security test suite and independent review before marking this phase done.


## Milestone 8 — Performance and horizontal scalability foundation
- [x] Redis-backed shared cache configuration with development fallback and bounded cache timeouts.
- [x] Celery worker and single-scheduler services; daily subscription notifications run through a retrying task.
- [x] Add composite indexes for enrolment, attendance and fee-payment access patterns.
- [x] Add a k6 baseline ramp test and performance/scaling runbook.
- [ ] Add explicit tenant-safe endpoint caching with invalidation tests for selected read-heavy endpoints.
- [ ] Run representative authenticated load tests in staging and record measured capacity.
- [ ] Move private media to shared object storage before multi-host API scaling.
- [ ] Configure production load balancing, connection pooling, metrics and alerting.

## Phase 27 — Production reliability and observability
- [x] Separate API liveness from database readiness while preserving the existing readiness URL.
- [x] Add regression tests for liveness independence, method restrictions and safe dependency failure responses.
- [x] Add a broker-mediated Celery worker health check to the Compose deployment baseline.
- [ ] Validate API readiness and worker recovery during controlled dependency interruptions in staging.
- [ ] Add authenticated synthetic load tests and record measured capacity.
- [ ] Add centralised metrics, log correlation, queue monitoring and alert routing.
- [ ] Complete database and private-media backup restoration drills.
- [ ] Implement shared private object storage and production load balancing before multi-host rollout.
