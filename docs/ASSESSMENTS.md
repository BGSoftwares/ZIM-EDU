# ZIM EDU Assessments and Examinations

The first assessment-engine release provides a school-scoped question bank, assessment builder, learner attempts, automatic objective marking, teacher marking for written responses, and results visibility for linked parents.

## Question bank

Supported question types:

- Multiple choice: options have stable IDs and one correct answer.
- True/false: boolean answer key.
- Short answer: exact accepted answer or a list of accepted variants (case-insensitive and trimmed).
- Essay / structured response: teacher-marked.

Questions are tagged by school, subject, optional topic and grade, and difficulty (foundation, standard, challenge). Teachers can create questions only for subjects and grades in their teaching allocations. Teachers see only questions they created; school administrators can manage the school bank.

## Assessments

An assessment belongs to one school, subject, grade, class group and academic year. Optional term, opening and closing times, duration and attempt allowance can be configured. Assessments are created as drafts and must contain at least one question before publication.

Teachers may build assessments only for class/subject allocations they teach, and can use their own active questions. School administrators can build assessments across their school. Published assessments are listed only to students with active enrolments in the target class.

## Attempts and marking

- A student can start or resume an in-progress attempt.
- The API enforces the published assessment window, duration and attempt allowance.
- Objective questions are marked automatically.
- Essays and structured responses remain submitted until a teacher marks them.
- Teachers can mark attempts for assessments they created and are allocated to teach; school administrators can mark any school assessment.
- A result is marked only when every response has a mark.
- Students see their own attempts and scores. Parents see only results for students explicitly linked to their account.

## API

All endpoints are under /api/schools/assessments/ and require an active account in an approved school.

| Method | Endpoint | Purpose |
|---|---|---|
| GET / POST | questions/ | List or create question-bank entries |
| POST | questions/{id}/activate/ | Activate a question |
| GET / POST | / | List or create draft assessments |
| POST | {id}/publish/ | Publish a draft |
| GET | available/ | List open assessments for the signed-in student |
| POST | {id}/start/ | Start or resume an attempt |
| POST | attempts/{id}/submit/ | Submit answers |
| POST | attempts/{id}/mark/ | Teacher/admin marking |
| GET | results/ | Own or linked learner results |
| GET | {id}/results/ | Assessment results for authorised managers |

## Security and data handling

- Every assessment, question and attempt is scoped to the authenticated school.
- Students can only start assessments for their active class enrolments.
- Parents are filtered through explicit parent–student links.
- Teachers must have the matching class and subject allocation.
- Answer keys are returned to question-bank managers only; they are omitted from learner assessment payloads.
- Learners cannot submit answers to question IDs outside their own attempt.
- Marks cannot exceed the question's configured maximum.
- Audit events record question creation, assessment creation/publication, submissions and marking.
- Assessment responses and answer keys are private school data. Do not expose these tables through public endpoints or frontend environment variables.

## Current limitations and next improvements

This is the first functional release, not a complete ZIMSEC examination authoring suite. Next improvements should include question editing/versioning, rich text and image attachments, multi-part structured questions, a secure answer autosave flow, timed exam countdown and accessibility checks, bulk question import, printable paper generation, moderation/approval workflows, analytics, and exportable learner reports. Short-answer auto-marking is exact-match only; teachers should review borderline answers rather than assume semantic marking.
