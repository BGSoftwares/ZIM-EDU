from django.conf import settings
from django.db import models
from django.db.models import Q


class TimetableEntry(models.Model):
    class_group = models.ForeignKey("schools.ClassGroup", on_delete=models.CASCADE, related_name="timetable_entries")
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="timetable_entries")
    subject = models.ForeignKey("schools.Subject", on_delete=models.PROTECT, related_name="timetable_entries")
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="timetable_entries")
    weekday = models.PositiveSmallIntegerField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    room = models.CharField(max_length=80, blank=True)
    effective_from = models.DateField(null=True, blank=True)
    effective_to = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["weekday", "start_time", "class_group__name"]
        constraints = [
            models.CheckConstraint(condition=Q(weekday__gte=0, weekday__lte=6), name="timetable_weekday_valid"),
            models.CheckConstraint(condition=Q(end_time__gt=models.F("start_time")), name="timetable_end_after_start"),
            models.UniqueConstraint(fields=["class_group", "weekday", "start_time"], name="timetable_class_slot_unique"),
            models.UniqueConstraint(fields=["teacher", "weekday", "start_time"], name="timetable_teacher_slot_unique"),
        ]
        indexes = [models.Index(fields=["school", "weekday", "start_time"], name="timetable_school_day_idx")]

    def __str__(self):
        return f"{self.class_group} · {self.subject} · {self.weekday}"


class AttendanceSession(models.Model):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="attendance_sessions")
    class_group = models.ForeignKey("schools.ClassGroup", on_delete=models.PROTECT, related_name="attendance_sessions")
    subject = models.ForeignKey("schools.Subject", null=True, blank=True, on_delete=models.PROTECT, related_name="attendance_sessions")
    session_date = models.DateField(db_index=True)
    period_label = models.CharField(max_length=60, default="Daily register")
    notes = models.CharField(max_length=500, blank=True)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="marked_attendance_sessions")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-session_date", "-created_at"]
        constraints = [models.UniqueConstraint(fields=["class_group", "session_date", "period_label"], name="attendance_class_date_period_unique")]
        indexes = [
            models.Index(fields=["school", "session_date"], name="attendance_school_date_idx"),
            models.Index(fields=["school", "class_group", "session_date"], name="att_school_class_date"),
        ]


class AttendanceRecord(models.Model):
    class Status(models.TextChoices):
        PRESENT = "present", "Present"
        ABSENT = "absent", "Absent"
        LATE = "late", "Late"
        EXCUSED = "excused", "Excused"

    session = models.ForeignKey(AttendanceSession, on_delete=models.CASCADE, related_name="records")
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="attendance_records")
    enrollment = models.ForeignKey("schools.Enrollment", on_delete=models.PROTECT, related_name="attendance_records")
    status = models.CharField(max_length=10, choices=Status.choices)
    note = models.CharField(max_length=250, blank=True)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="attendance_records_marked")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["session", "enrollment"], name="attendance_session_enrolment_unique")]
        indexes = [
            models.Index(fields=["school", "enrollment"], name="attendance_school_enrol_idx"),
            models.Index(fields=["school", "session", "status"], name="att_school_session_status"),
        ]
