import django.db.models.deletion
import schools.resource_models
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("schools", "0002_academic_configuration"),
    ]

    operations = [
        migrations.CreateModel(
            name="LearningResource",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=200)),
                ("description", models.TextField(blank=True)),
                ("category", models.CharField(choices=[("textbook", "Textbook"), ("notes", "Study notes"), ("past_paper", "Past examination paper"), ("marking_guide", "Marking guide"), ("video", "Video lesson"), ("flashcard", "Flashcards"), ("worked_example", "Worked example"), ("other", "Other")], max_length=24)),
                ("file", models.FileField(upload_to=schools.resource_models.resource_upload_path)),
                ("original_filename", models.CharField(max_length=255)),
                ("file_size", models.PositiveBigIntegerField(default=0)),
                ("content_type", models.CharField(blank=True, max_length=120)),
                ("status", models.CharField(choices=[("draft", "Draft"), ("pending", "Pending review"), ("published", "Published"), ("rejected", "Rejected"), ("archived", "Archived")], db_index=True, default="draft", max_length=16)),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("review_note", models.CharField(blank=True, max_length=500)),
                ("download_count", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("academic_year", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="learning_resources", to="schools.academicyear")),
                ("class_group", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="learning_resources", to="schools.classgroup")),
                ("grade", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="learning_resources", to="schools.grade")),
                ("reviewed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="reviewed_learning_resources", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="learning_resources", to="schools.school")),
                ("subject", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="learning_resources", to="schools.subject")),
                ("uploaded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="uploaded_learning_resources", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddIndex(
            model_name="learningresource",
            index=models.Index(fields=["school", "status", "created_at"], name="resource_school_status_created"),
        ),
        migrations.AddIndex(
            model_name="learningresource",
            index=models.Index(fields=["school", "category"], name="resource_school_category"),
        ),
    ]
