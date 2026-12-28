# Phase 20 — Report cards, headmaster comments and results publishing

## Workflow
1. A school administrator generates draft report cards for the active learners in a class and term. Generation is idempotent.
2. Teachers enter or update marks only for subjects allocated to them in that class. Marks use an explicit maximum and are validated server-side.
3. The school administrator reviews the draft, adds teacher/headmaster comments, and publishes each report card.
4. Students and linked parents can access only published report cards. Published cards and their marks/comments are locked against ordinary edits.

## API
- `GET /api/schools/report-cards/` — role-scoped report cards.
- `POST /api/schools/report-cards/generate/` — school-admin draft generation with `class_group_id` and `term_id`.
- `POST /api/schools/report-cards/subject-results/` — teacher/admin mark entry with `report_card_id`, `subject_id`, `marks_obtained`, optional `maximum_marks` and `teacher_remarks`.
- `POST /api/schools/report-cards/{id}/comments/` — school-admin comments.
- `POST /api/schools/report-cards/{id}/publish/` — school-admin publication.
- `GET /api/schools/report-cards/{id}/` — detail with the same privacy rules.

## Safeguards
- School scope is derived from the authenticated account; browser-supplied school IDs are never trusted.
- A report card is generated only for a learner actively enrolled in the selected class.
- Class and term must belong to the same school and academic year.
- Teachers must have an explicit allocation for each subject they mark.
- Marks must be finite, non-negative and no greater than the maximum mark.
- Publication requires at least one subject result and records the publishing administrator and timestamp.
- Students and parents see published cards only; parent access requires an explicit parent–student link.
- All material actions are audited. No credentials or secrets are exposed to the frontend.

## Scope notes
This phase stores school-approved term marks and comments. It does not invent pass thresholds, letter-grade bands, subject weighting, statutory ZIMSEC grading rules or automatic promotion decisions. Those require school-configured policy. PDF/print templates and transcript signing are follow-on work.
