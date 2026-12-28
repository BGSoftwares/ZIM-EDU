from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0014_timetable_attendance"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ReportCard",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(choices=[("draft", "Draft"), ("published", "Published")], db_index=True, default="draft", max_length=12)),
                ("teacher_comment", models.TextField(blank=True)),
                ("headmaster_comment", models.TextField(blank=True)),
                ("published_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("academic_year", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="report_cards", to="schools.academicyear")),
                ("class_group", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="report_cards", to="schools.classgroup")),
                ("published_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="published_report_cards", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="report_cards", to="schools.school")),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="report_cards", to=settings.AUTH_USER_MODEL)),
                ("term", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="report_cards", to="schools.term")),
            ],
            options={"ordering": ["student__last_name", "student__first_name"]},
        ),
        migrations.AddConstraint(
            model_name="reportcard",
            constraint=models.UniqueConstraint(fields=("student", "term"), name="uniq_report_card_student_term"),
        ),
        migrations.AddIndex(
            model_name="reportcard",
            index=models.Index(fields=["school", "class_group", "term", "status"], name="report_school_class_term"),
        ),
        migrations.CreateModel(
            name="ReportCardSubjectResult",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("marks_obtained", models.DecimalField(decimal_places=2, max_digits=7)),
                ("maximum_marks", models.DecimalField(decimal_places=2, default=100, max_digits=7)),
                ("teacher_remarks", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("entered_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="entered_report_card_results", to=settings.AUTH_USER_MODEL)),
                ("report_card", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="subject_results", to="schools.reportcard")),
                ("subject", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="report_card_results", to="schools.subject")),
            ],
            options={"ordering": ["subject__name"]},
        ),
        migrations.AddConstraint(model_name="reportcardsubjectresult", constraint=models.UniqueConstraint(fields=("report_card", "subject"), name="uniq_report_card_subject")),
        migrations.AddConstraint(model_name="reportcardsubjectresult", constraint=models.CheckConstraint(condition=models.Q(("marks_obtained__gte", 0)), name="report_marks_nonnegative")),
        migrations.AddConstraint(model_name="reportcardsubjectresult", constraint=models.CheckConstraint(condition=models.Q(("maximum_marks__gt", 0)), name="report_max_marks_positive")),
        migrations.AddConstraint(model_name="reportcardsubjectresult", constraint=models.CheckConstraint(condition=models.Q(("marks_obtained__lte", models.F("maximum_marks"))), name="report_marks_within_max")),
    ]
