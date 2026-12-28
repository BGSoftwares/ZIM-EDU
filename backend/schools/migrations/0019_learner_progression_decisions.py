import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0018_weighted_results_transcripts"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="LearnerProgressionDecision",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("decision", models.CharField(choices=[("graduate", "Graduate"), ("repeat", "Repeat year")], max_length=12)),
                ("effective_on", models.DateField()),
                ("reason", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("decided_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="learner_progression_decisions", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="learner_progression_decisions", to="schools.school")),
                ("source_enrollment", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="progression_decision", to="schools.enrollment")),
                ("target_class", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="progression_decisions", to="schools.classgroup")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddIndex(
            model_name="learnerprogressiondecision",
            index=models.Index(fields=["school", "decision", "effective_on"], name="school_prog_decision_idx"),
        ),
    ]
