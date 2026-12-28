import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("schools", "0004_learning_resource"),
    ]

    operations = [
        migrations.CreateModel(
            name="AssessmentQuestion",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("question_type", models.CharField(choices=[("mcq", "Multiple choice"), ("short", "Short answer"), ("structured", "Structured response"), ("essay", "Essay")], max_length=12)),
                ("prompt", models.TextField()),
                ("options", models.JSONField(blank=True, default=list)),
                ("correct_option", models.CharField(blank=True, max_length=10)),
                ("answer_key", models.TextField(blank=True)),
                ("explanation", models.TextField(blank=True)),
                ("default_marks", models.PositiveSmallIntegerField(default=1)),
                ("difficulty", models.CharField(choices=[("foundation", "Foundation"), ("standard", "Standard"), ("advanced", "Advanced")], default="standard", max_length=12)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_assessment_questions", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="assessment_questions", to="schools.school")),
                ("subject", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assessment_questions", to="schools.subject")),
                ("topic", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="assessment_questions", to="schools.topic")),
            ],
            options={"ordering": ["subject__name", "created_at"]},
        ),
        migrations.CreateModel(
            name="Assessment",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=200)),
                ("instructions", models.TextField(blank=True)),
                ("assessment_type", models.CharField(choices=[("practice", "Practice"), ("quiz", "Quiz"), ("test", "Test"), ("exam", "Examination")], default="test", max_length=12)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("published", "Published"), ("closed", "Closed")], db_index=True, default="draft", max_length=12)),
                ("opens_at", models.DateTimeField(blank=True, null=True)),
                ("closes_at", models.DateTimeField(blank=True, null=True)),
                ("duration_minutes", models.PositiveSmallIntegerField(default=60)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("academic_year", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assessments", to="schools.academicyear")),
                ("class_group", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assessments", to="schools.classgroup")),
                ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_assessments", to=settings.AUTH_USER_MODEL)),
                ("grade", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assessments", to="schools.grade")),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="assessments", to="schools.school")),
                ("subject", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assessments", to="schools.subject")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="AssessmentItem",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("sequence", models.PositiveSmallIntegerField(default=1)),
                ("marks", models.PositiveSmallIntegerField(default=1)),
                ("assessment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="items", to="schools.assessment")),
                ("question", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assessment_items", to="schools.assessmentquestion")),
            ],
            options={"ordering": ["sequence", "id"]},
        ),
        migrations.CreateModel(
            name="AssessmentAttempt",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("status", models.CharField(choices=[("in_progress", "In progress"), ("submitted", "Submitted"), ("marked", "Marked")], db_index=True, default="in_progress", max_length=16)),
                ("started_at", models.DateTimeField(auto_now_add=True)),
                ("submitted_at", models.DateTimeField(blank=True, null=True)),
                ("score", models.DecimalField(blank=True, decimal_places=2, max_digits=8, null=True)),
                ("assessment", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="attempts", to="schools.assessment")),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="assessment_attempts", to="schools.school")),
                ("student", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assessment_attempts", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-started_at"]},
        ),
        migrations.CreateModel(
            name="AssessmentResponse",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("answer_text", models.TextField(blank=True)),
                ("selected_option", models.CharField(blank=True, max_length=10)),
                ("awarded_marks", models.DecimalField(blank=True, decimal_places=2, max_digits=7, null=True)),
                ("feedback", models.TextField(blank=True)),
                ("marked_at", models.DateTimeField(blank=True, null=True)),
                ("attempt", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="responses", to="schools.assessmentattempt")),
                ("item", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="responses", to="schools.assessmentitem")),
                ("marked_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="marked_assessment_responses", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AddIndex(
            model_name="assessmentquestion",
            index=models.Index(fields=["school", "subject", "question_type"], name="assess_q_school_subject_type"),
        ),
        migrations.AddIndex(
            model_name="assessment",
            index=models.Index(fields=["school", "class_group", "status"], name="assess_school_class_status"),
        ),
        migrations.AddIndex(
            model_name="assessmentattempt",
            index=models.Index(fields=["school", "student", "status"], name="assess_attempt_student_status"),
        ),
        migrations.AddConstraint(
            model_name="assessmentitem",
            constraint=models.UniqueConstraint(fields=("assessment", "question"), name="uniq_assessment_question"),
        ),
        migrations.AddConstraint(
            model_name="assessmentitem",
            constraint=models.UniqueConstraint(fields=("assessment", "sequence"), name="uniq_assessment_sequence"),
        ),
        migrations.AddConstraint(
            model_name="assessmentattempt",
            constraint=models.UniqueConstraint(fields=("assessment", "student"), name="uniq_assessment_student_attempt"),
        ),
        migrations.AddConstraint(
            model_name="assessmentresponse",
            constraint=models.UniqueConstraint(fields=("attempt", "item"), name="uniq_attempt_item_response"),
        ),
    ]
