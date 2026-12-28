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
- [ ] Email verification for newly created accounts.
- [ ] MFA for privileged users.
- [ ] Complete object-level tenant policy for future academic, content, finance and reporting models.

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
- [x] School-scoped question bank and assessment builder for MCQ, true/false, short answer and essay questions.\n- [x] Assessment publication, class enrolment targeting and controlled learner attempts.
- [x] Automatic objective marking and teacher-marked written responses.
- [ ] Learner progress and teacher/class analytics.
- [x] Student results and parent access to explicitly linked learner assessment results.\n- [ ] Learner progress analytics, class comparisons and exportable reports.

## Milestone 5 — AI learning assistant
- [ ] Provider abstraction and secure key management.
- [ ] Approved-content ingestion and retrieval.
- [ ] Source-aware tutoring and answer quality safeguards.
- [ ] Generated practice material clearly labelled as AI-created.

## Milestone 6 — Commercial operations
- [ ] Configurable subscription plans and subject entitlements.
- [ ] Payment provider integration and server-side verification.
- [ ] Invoice and receipt records.
- [ ] Auditable school partnership allocation ledger.

## Milestone 7 — Production readiness
- [ ] CI/CD, containers and deployment configuration.
- [ ] Database backups and restore drill.
- [ ] Security, accessibility and performance testing.
- [ ] Monitoring, alerting and operational documentation.

## Definition of done
A feature is complete only when backend authorization, validation, tests, frontend integration, error states and documentation are in place. Mock data and visual placeholders do not count as production functionality.
