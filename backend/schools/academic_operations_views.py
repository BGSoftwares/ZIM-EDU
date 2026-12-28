from django.db import IntegrityError, transaction
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils.dateparse import parse_date, parse_time
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsApprovedSchoolMember
from .academic_models import ClassGroup, Enrollment, ParentStudentLink, TeacherAllocation
from .academic_operations_models import AttendanceRecord, AttendanceSession, TimetableEntry
from .academic_models import Subject
from accounts.audit import record_audit_event


def _school_admin(user):
    return user.role == "school_admin" and bool(user.school_id)


def _teacher_can_access(user, group, subject=None):
    qs = TeacherAllocation.objects.filter(school_id=user.school_id, teacher=user, class_group=group)
    return qs.filter(subject=subject).exists() if subject else qs.exists()


def _class_accessible(user, group):
    if user.role == "school_admin":
        return group.school_id == user.school_id
    if user.role == "teacher":
        return group.school_id == user.school_id and _teacher_can_access(user, group)
    if user.role == "student":
        return Enrollment.objects.filter(school_id=user.school_id, student=user, class_group=group, status=Enrollment.Status.ACTIVE).exists()
    if user.role == "parent":
        return ParentStudentLink.objects.filter(
            school_id=user.school_id, parent=user,
            student__academic_enrollments__school_id=user.school_id,
            student__academic_enrollments__class_group=group,
            student__academic_enrollments__status=Enrollment.Status.ACTIVE,
        ).exists()
    return False


def _timetable_data(item):
    return {
        "id": item.id, "class_group_id": item.class_group_id, "class_name": item.class_group.name,
        "grade": item.class_group.grade.name, "subject_id": item.subject_id, "subject": item.subject.name,
        "teacher_id": item.teacher_id, "teacher": item.teacher.get_full_name() or item.teacher.username,
        "weekday": item.weekday, "start_time": item.start_time.strftime("%H:%M"),
        "end_time": item.end_time.strftime("%H:%M"), "room": item.room,
        "effective_from": item.effective_from.isoformat() if item.effective_from else None,
        "effective_to": item.effective_to.isoformat() if item.effective_to else None,
    }


class TimetableView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        user = request.user
        qs = TimetableEntry.objects.filter(school_id=user.school_id).select_related(
            "class_group", "class_group__grade", "subject", "teacher"
        )
        class_id = request.query_params.get("class_group")
        if user.role == "teacher":
            qs = qs.filter(teacher=user)
        elif user.role == "student":
            qs = qs.filter(class_group__enrollments__student=user, class_group__enrollments__status=Enrollment.Status.ACTIVE)
        elif user.role == "parent":
            qs = qs.filter(class_group__enrollments__student__linked_guardians__parent=user, class_group__enrollments__status=Enrollment.Status.ACTIVE)
        elif user.role != "school_admin":
            return Response({"detail": "Timetable access is not available for this role."}, status=403)
        if class_id:
            qs = qs.filter(class_group_id=class_id)
        return Response({"entries": [_timetable_data(item) for item in qs.distinct()]})

    def post(self, request):
        user = request.user
        if not _school_admin(user):
            return Response({"detail": "Only a school administrator can manage the timetable."}, status=403)
        data = request.data
        try:
            group = ClassGroup.objects.get(pk=int(data.get("class_group")), school_id=user.school_id, is_active=True)
            subject = Subject.objects.get(pk=int(data.get("subject")), school_id=user.school_id, is_active=True)
            teacher_id = int(data.get("teacher"))
            teacher = get_user_model().objects.get(pk=teacher_id, school_id=user.school_id, role="teacher", is_active=True)
            weekday = int(data.get("weekday"))
            start_time, end_time = parse_time(str(data.get("start_time", ""))), parse_time(str(data.get("end_time", "")))
            room = str(data.get("room", "")).strip()
            raw_from, raw_to = data.get("effective_from"), data.get("effective_to")
            effective_from = parse_date(raw_from) if raw_from else None
            effective_to = parse_date(raw_to) if raw_to else None
            if (raw_from and effective_from is None) or (raw_to and effective_to is None):
                raise ValueError
            if weekday not in range(7) or not start_time or not end_time or end_time <= start_time or len(room) > 80:
                raise ValueError
            if effective_from and effective_to and effective_to < effective_from:
                raise ValueError
            if effective_from and (effective_from < group.academic_year.start_date or effective_from > group.academic_year.end_date):
                raise ValueError
            if effective_to and (effective_to < group.academic_year.start_date or effective_to > group.academic_year.end_date):
                raise ValueError
        except (ValueError, TypeError, ClassGroup.DoesNotExist, Subject.DoesNotExist):
            return Response({"detail": "Select a valid school class, subject, teacher, weekday and time range."}, status=400)
        except get_user_model().DoesNotExist:
            return Response({"detail": "Select an active teacher belonging to your school."}, status=400)
        if group.academic_year_id is None or subject.curriculum.school_id != user.school_id:
            return Response({"detail": "The selected academic records do not belong to your school."}, status=400)
        if not TeacherAllocation.objects.filter(school_id=user.school_id, teacher=teacher, class_group=group, subject=subject).exists():
            return Response({"detail": "The teacher must be allocated to this class and subject before a timetable slot is assigned."}, status=400)

        conflict_scope = Q(teacher=teacher) | Q(class_group=group)
        if room:
            conflict_scope |= Q(room__iexact=room)
        clashes = TimetableEntry.objects.filter(
            school_id=user.school_id, weekday=weekday,
            start_time__lt=end_time, end_time__gt=start_time,
        ).filter(conflict_scope)
        if effective_from:
            clashes = clashes.filter(Q(effective_to__isnull=True) | Q(effective_to__gte=effective_from))
        if effective_to:
            clashes = clashes.filter(Q(effective_from__isnull=True) | Q(effective_from__lte=effective_to))
        if clashes.exists():
            return Response({"detail": "This time overlaps an existing lesson for the selected teacher or class."}, status=409)
        try:
            item = TimetableEntry.objects.create(
                school=user.school, class_group=group, subject=subject, teacher=teacher,
                weekday=weekday, start_time=start_time, end_time=end_time, room=room,
                effective_from=effective_from, effective_to=effective_to,
            )
        except IntegrityError:
            return Response({"detail": "This class already has a timetable entry at that start time."}, status=409)
        record_audit_event(action="academic.timetable_entry_created", actor=user, school=user.school, target=item, request=request)
        return Response(_timetable_data(item), status=201)

    def delete(self, request):
        if not _school_admin(request.user):
            return Response({"detail": "Only a school administrator can remove timetable entries."}, status=403)
        try:
            item = TimetableEntry.objects.get(pk=int(request.query_params.get("id", "")), school_id=request.user.school_id)
        except (ValueError, TypeError, TimetableEntry.DoesNotExist):
            return Response({"detail": "Timetable entry not found."}, status=404)
        record_audit_event(action="academic.timetable_entry_deleted", actor=request.user, school=request.user.school, target=item, request=request)
        item.delete()
        return Response(status=204)


class AttendanceView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        user = request.user
        qs = AttendanceSession.objects.filter(school_id=user.school_id).select_related("class_group", "class_group__grade", "subject", "marked_by").prefetch_related("records__enrollment__student")
        class_id = request.query_params.get("class_group")
        date_from, date_to = request.query_params.get("from"), request.query_params.get("to")
        if date_from:
            parsed = parse_date(date_from)
            if not parsed:
                return Response({"detail": "from must use YYYY-MM-DD."}, status=400)
            qs = qs.filter(session_date__gte=parsed)
        if date_to:
            parsed = parse_date(date_to)
            if not parsed:
                return Response({"detail": "to must use YYYY-MM-DD."}, status=400)
            qs = qs.filter(session_date__lte=parsed)
        if date_from and date_to and parse_date(date_from) > parse_date(date_to):
            return Response({"detail": "The from date cannot be later than the to date."}, status=400)
        if class_id and user.role in ("school_admin", "teacher") and request.query_params.get("roster") == "1":
            try:
                group = ClassGroup.objects.get(pk=int(class_id), school_id=user.school_id, is_active=True)
            except (ValueError, TypeError, ClassGroup.DoesNotExist):
                return Response({"detail": "Class not found."}, status=404)
            if user.role == "teacher" and not _teacher_can_access(user, group):
                return Response({"detail": "You are not allocated to this class."}, status=403)
            roster = Enrollment.objects.filter(
                school_id=user.school_id, class_group=group, status=Enrollment.Status.ACTIVE
            ).select_related("student").order_by("student__last_name", "student__first_name")
            return Response({"roster": [{
                "student_id": item.student_id,
                "name": item.student.get_full_name() or item.student.username,
            } for item in roster]})
        if user.role == "teacher":
            qs = qs.filter(class_group__teacher_allocations__teacher=user)
        elif user.role == "student":
            qs = qs.filter(records__enrollment__student=user)
        elif user.role == "parent":
            qs = qs.filter(records__enrollment__student__linked_guardians__parent=user)
        elif user.role != "school_admin":
            return Response({"detail": "Attendance access is not available for this role."}, status=403)
        if class_id:
            qs = qs.filter(class_group_id=class_id)
        sessions = []
        for session in qs.distinct()[:200]:
            records = session.records.all()
            if user.role == "student":
                records = records.filter(enrollment__student=user)
            elif user.role == "parent":
                records = records.filter(enrollment__student__linked_guardians__parent=user)
            sessions.append({
                "id": session.id, "class_group_id": session.class_group_id, "class_name": session.class_group.name,
                "session_date": session.session_date.isoformat(), "period_label": session.period_label,
                "subject": session.subject.name if session.subject else "Daily register",
                "marked_by": session.marked_by.get_full_name() or session.marked_by.username,
                "records": [{
                    "student_id": record.enrollment.student_id,
                    "student": record.enrollment.student.get_full_name() or record.enrollment.student.username,
                    "status": record.status, "note": record.note,
                } for record in records],
            })
        return Response({"sessions": sessions, "limit": 200})

    def post(self, request):
        user = request.user
        if user.role not in ("school_admin", "teacher") or not user.school_id:
            return Response({"detail": "Only school administrators and teachers can take attendance."}, status=403)
        data = request.data
        try:
            group = ClassGroup.objects.get(pk=int(data.get("class_group")), school_id=user.school_id, is_active=True)
            session_date = parse_date(str(data.get("session_date", "")))
            period = str(data.get("period_label", "Daily register")).strip() or "Daily register"
            notes = str(data.get("notes", "")).strip()
            subject_id = data.get("subject")
            subject = Subject.objects.get(pk=int(subject_id), school_id=user.school_id) if subject_id else None
            submitted = data.get("records")
            if not session_date or len(period) > 60 or len(notes) > 500 or not isinstance(submitted, list) or not submitted:
                raise ValueError
            if session_date < group.academic_year.start_date or session_date > group.academic_year.end_date:
                return Response({"detail": "Attendance date must fall within the class academic year."}, status=400)
        except (ValueError, TypeError, ClassGroup.DoesNotExist, Subject.DoesNotExist):
            return Response({"detail": "Provide a valid class, date, period, optional subject and attendance record list."}, status=400)
        if user.role == "teacher" and not _teacher_can_access(user, group, subject):
            return Response({"detail": "You may only mark attendance for your allocated classes and subjects."}, status=403)
        if subject and not TeacherAllocation.objects.filter(school_id=user.school_id, class_group=group, subject=subject).exists():
            return Response({"detail": "The selected subject is not allocated to this class."}, status=400)
        active = {item.student_id: item for item in Enrollment.objects.filter(
            school_id=user.school_id, class_group=group, status=Enrollment.Status.ACTIVE
        ).select_related("student")}
        if not active:
            return Response({"detail": "This class has no active student enrolments."}, status=400)
        seen = set()
        validated = []
        allowed = set(AttendanceRecord.Status.values)
        for row in submitted:
            try:
                student_id, value = int(row.get("student_id")), str(row.get("status", "")).lower()
                note = str(row.get("note", "")).strip()
                if student_id in seen or student_id not in active or value not in allowed or len(note) > 250:
                    raise ValueError
                seen.add(student_id)
                validated.append((active[student_id], value, note))
            except (ValueError, TypeError, AttributeError):
                return Response({"detail": "Each attendance record must reference a unique active learner in this class and use present, absent, late or excused."}, status=400)
        if seen != set(active):
            return Response({"detail": "Submit an attendance status for every active learner in the class."}, status=400)

        with transaction.atomic():
            session, created = AttendanceSession.objects.get_or_create(
                school=user.school, class_group=group, session_date=session_date, period_label=period,
                defaults={"subject": subject, "notes": notes, "marked_by": user},
            )
            if not created and session.subject_id != (subject.id if subject else None):
                return Response({"detail": "A register already exists for this class, date and period with a different subject."}, status=409)
            for enrollment, value, note in validated:
                AttendanceRecord.objects.update_or_create(
                    session=session, enrollment=enrollment,
                    defaults={"school": user.school, "status": value, "note": note, "marked_by": user},
                )
            record_audit_event(action="academic.attendance_recorded" if created else "academic.attendance_updated", actor=user, school=user.school, target=session, metadata={"class_group_id": group.id, "record_count": len(validated)}, request=request)
        return Response({"detail": "Attendance register saved.", "session_id": session.id, "record_count": len(validated), "created": created}, status=201 if created else 200)
