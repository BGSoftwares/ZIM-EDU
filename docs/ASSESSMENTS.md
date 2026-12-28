# Assessments and examinations

The assessment module is built on the school's existing academic configuration. It does not create duplicate curriculum, subject, grade, class, academic-year, teacher-allocation or enrolment records.

## Current capabilities

- School-scoped question bank for multiple-choice, short-answer, structured-response and essay questions.
- Questions are associated with an existing school subject and optional topic.
- Teachers can add questions only for subjects allocated to them.
- Teachers can create draft assessments only for a class and subject in their teaching allocation.
- School administrators can manage assessments within their own school.
- Assessments support practice, quiz, test and examination types, an opening/closing window and a duration.
- Publishing makes the paper visible only to active learners enrolled in its target class.
- One attempt per learner and assessment; answers are saved against the attempt.
- Multiple-choice questions are marked automatically. Written responses remain pending until a teacher marks them.
- Teachers can award marks and feedback to written responses; the final score is calculated when all responses are marked.
- Parents can see result summaries only for learners explicitly linked to their account.

## API

All routes are under /api/schools/.

| Endpoint | Purpose |
| --- | --- |
| assessments/questions/ | List/create school question-bank entries |
| assessments/ | List/create assessments |
| assessments/<id>/publish/ | Publish a draft assessment |
| assessments/<id>/attempts/ | Start an attempt or list attempts |
| assessments/attempts/<id>/ | Read an attempt and its responses |
| assessments/attempts/<id>/responses/ | Save a learner response |
| assessments/attempts/<id>/submit/ | Submit an attempt and auto-mark objective responses |
| assessments/attempts/<id>/mark/ | Mark written responses |
| assessments/results/ | Read role-scoped result summaries |

## Answer-key and tenant protections

- Student assessment payloads contain question prompts and options but omit correct_option, answer_key and explanations.
- A learner can start an assessment only when it is published, belongs to their school and targets one of their active class enrolments.
- Teacher question and assessment operations are constrained by subject/class allocations.
- Attempt reads are restricted to the learner who owns the attempt or an authorised assessment manager.
- Parent results are restricted to linked learners.
- School identifiers are assigned from the authenticated account; clients cannot select another school.
- The schema is introduced in migration 0005_assessments.py; 0006_merge_assessment_migrations.py joins the existing school migration branches.

## Operational notes

- Assessment scheduling uses the server's timezone-aware timestamps. Configure server time correctly.
- The first release permits one attempt per learner per assessment. Retakes, accommodations, invigilation, question randomisation, rubric builders, exam timetables and exports are future enhancements.
- Multiple-choice marking is automatic; short, structured and essay responses require teacher marking.
