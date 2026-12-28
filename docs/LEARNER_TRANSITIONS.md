# Learner promotion and transfer — Phase 19

## API

Endpoint: `/api/schools/academic/enrolments/transition/`

### Load a source roster

`GET ?class_group=<class-id>` is restricted to school administrators. The class must be active and belong to the administrator's approved school. The response contains active learner IDs, names and enrolment IDs only.

### Promote learners

`POST` accepts `action=promote`, `source_class`, `target_class`, `effective_on` (YYYY-MM-DD) and a unique `learner_ids` array (up to 500).

Promotion requires a later academic year and a higher grade/education-level sequence. The effective date must fall within the target year. Existing source enrolments become completed and new active target enrolments are created in one database transaction.

### Transfer learners

Use `action=transfer` with the same payload shape. A transfer must remain in the same academic year. Source enrolments become withdrawn and new active target enrolments are created.

## Safeguards

- Only an approved school administrator can view transition rosters or submit a batch.
- School ownership and active learner enrolments are derived and validated on the server; browser-provided IDs cannot cross school boundaries.
- Duplicate IDs, missing/inactive source enrolments, existing target enrolments and same-class transitions are rejected.
- The target class capacity is checked while its row is locked. A failed batch makes no partial changes.
- Historical enrolment rows are retained; the workflow never deletes a learner's prior class history.
- Each successful batch writes an audit event with actor, school, source/target classes, learner IDs, count and effective date.
- The endpoint does not alter learner accounts, parent links, assessment history, attendance records, billing data or passwords.

This phase does not automatically decide whether a learner has passed. School administrators must select the correct target class after reviewing academic results and school policy. Graduation, repeat-year decisions, report-card publishing and bulk academic-year setup remain separate workflows.
