# Learning analytics

ZIM EDU derives learner and class performance analytics from the existing assessment, attempt, response, academic-year, class, subject, enrolment and parent-link records. This release introduces no additional database tables or migrations.

## Metrics

- Marked attempts only are included in score averages and pass-rate calculations. In-progress and submitted-but-unmarked attempts are excluded.
- Percentage is calculated as awarded marks divided by the assessment's total marks.
- The initial pass-rate reference threshold is 50%. Results below 50% are counted as needing support. This is a reporting convention in this release, not a configurable school grading policy.
- Summaries include marked attempts, learners with marked attempts, average percentage, pass rate, pass count and support count.
- Results are grouped by subject, class and learner, with a recent-results list.
- School administrators can view school-wide summaries; teachers are restricted to their assigned class-and-subject allocations; students see only their own records; parents see only explicitly linked learners.

## Endpoint

GET /api/schools/assessments/analytics/

Optional numeric filters:
- academic_year: academic year ID
- class_group: class group ID
- subject: subject ID

The endpoint returns summary, subjects, classes, learners, recent_results and pass_threshold. Learner-level aggregate rows are provided only to teachers and school administrators.

## Privacy and data integrity

- The authenticated user's school is always used as the tenant boundary; the client cannot submit a school identifier.
- Teacher access is intersected with existing teacher allocations.
- Parent access is intersected with existing parent–student links.
- Student access is limited to the authenticated student account.
- Only completed, teacher-marked attempts contribute to percentages. Unmarked written responses are not treated as zero.
- The API returns aggregate metrics and assessment result summaries, not answer keys or written response content.

## Limitations and next improvements

The pass threshold is currently fixed at 50%; configurable grading scales, ZIMSEC subject grade boundaries, term reports, downloadable report cards, attendance correlation and longitudinal trend visualisations are future work.
