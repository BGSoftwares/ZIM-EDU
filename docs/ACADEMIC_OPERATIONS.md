# Academic operations — Phase 18

## Timetables

The school administrator manages the weekly timetable at `/api/schools/academic/timetable/`.

- `GET` returns the signed-in role's permitted timetable.
- `POST` creates a timetable entry; the class, subject and active teacher must belong to the school, and the teacher must already have a matching teacher allocation.
- `DELETE?id=<entry-id>` removes a school-owned entry and writes an audit event.
- Weekdays use Monday = 0 through Sunday = 6.
- The API rejects invalid time ranges and overlapping class/teacher slots. Optional effective dates bound the timetable's active period.

Teachers see their assigned timetable. Students see timetables for active class enrolments. Parents see timetables for their linked learners. Platform and finance roles do not receive academic timetable access.

## Attendance

The attendance API is `/api/schools/academic/attendance/`.

- `GET` returns registers available to the signed-in user.
- `GET?class_group=<id>&roster=1` returns the active class roster only to the school administrator or a teacher allocated to that class.
- `POST` creates or updates a register for a class, date and period. It requires one valid status for every active enrolment in that class.
- Allowed statuses: `present`, `absent`, `late`, `excused`.
- A unique class/date/period constraint prevents duplicate registers. Re-submitting the same register updates its individual learner statuses.

Teachers can mark attendance only for allocated classes and, where a subject is specified, their allocated subject. School administrators can mark registers for their school. Students and parents have read-only access; student payloads are restricted to the signed-in student, while parent payloads are restricted to linked learners.

## Data protection and audit

All records are scoped to the authenticated user's approved school. Class rosters are never accepted from the browser as authoritative; the API derives the active enrolment list from the database and validates submitted learner IDs against it. Timetable creation/removal and attendance saves write audit events. The Django admin exposes read-only operational audit screens.

This milestone does not yet implement learner promotion, school-wide timetable templates, room-capacity scheduling, statutory attendance returns or report-card publishing. These remain separate academic workflows.
