from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0013_school_cashbook"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="TimetableEntry",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("weekday", models.PositiveSmallIntegerField()),
                ("start_time", models.TimeField()),
                ("end_time", models.TimeField()),
                ("room", models.CharField(blank=True, max_length=80)),
                ("effective_from", models.DateField(blank=True, null=True)),
                ("effective_to", models.DateField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("class_group", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="timetable_entries", to="schools.classgroup")),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="timetable_entries", to="schools.school")),
                ("subject", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="timetable_entries", to="schools.subject")),
                ("teacher", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="timetable_entries", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["weekday", "start_time", "class_group__name"]},
        ),
        migrations.AddConstraint(model_name="timetableentry", constraint=models.CheckConstraint(condition=models.Q(("weekday__gte", 0), ("weekday__lte", 6)), name="timetable_weekday_valid")),
        migrations.AddConstraint(model_name="timetableentry", constraint=models.CheckConstraint(condition=models.Q(("end_time__gt", models.F("start_time"))), name="timetable_end_after_start")),
        migrations.AddConstraint(model_name="timetableentry", constraint=models.UniqueConstraint(fields=("class_group", "weekday", "start_time"), name="timetable_class_slot_unique")),
        migrations.AddConstraint(model_name="timetableentry", constraint=models.UniqueConstraint(fields=("teacher", "weekday", "start_time"), name="timetable_teacher_slot_unique")),
        migrations.AddIndex(model_name="timetableentry", index=models.Index(fields=["school", "weekday", "start_time"], name="timetable_school_day_idx")),
        migrations.CreateModel(
            name="AttendanceSession",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("session_date", models.DateField(db_index=True)),
                ("period_label", models.CharField(default="Daily register", max_length=60)),
                ("notes", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("class_group", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="attendance_sessions", to="schools.classgroup")),
                ("marked_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="marked_attendance_sessions", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attendance_sessions", to="schools.school")),
                ("subject", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="attendance_sessions", to="schools.subject")),
            ],
            options={"ordering": ["-session_date", "-created_at"]},
        ),
        migrations.AddConstraint(model_name="attendancesession", constraint=models.UniqueConstraint(fields=("class_group", "session_date", "period_label"), name="attendance_class_date_period_unique")),
        migrations.AddIndex(model_name="attendancesession", index=models.Index(fields=["school", "session_date"], name="attendance_school_date_idx")),
        migrations.CreateModel(
            name="AttendanceRecord",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(choices=[("present", "Present"), ("absent", "Absent"), ("late", "Late"), ("excused", "Excused")], max_length=10)),
                ("note", models.CharField(blank=True, max_length=250)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("enrollment", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="attendance_records", to="schools.enrollment")),
                ("marked_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="attendance_records_marked", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attendance_records", to="schools.school")),
                ("session", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="records", to="schools.attendancesession")),
            ],
        ),
        migrations.AddConstraint(model_name="attendancerecord", constraint=models.UniqueConstraint(fields=("session", "enrollment"), name="attendance_session_enrolment_unique")),
        migrations.AddIndex(model_name="attendancerecord", index=models.Index(fields=["school", "enrollment"], name="attendance_school_enrol_idx")),
    ]
