from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0017_school_fees"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ReportCardAssessmentWeight",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("assessment_type", models.CharField(choices=[("practice", "Practice"), ("quiz", "Quiz"), ("test", "Test"), ("exam", "Examination")], max_length=12)),
                ("weight_percentage", models.DecimalField(decimal_places=2, max_digits=5)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("class_group", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="assessment_weights", to="schools.classgroup")),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="report_card_assessment_weights", to="schools.school")),
                ("subject", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="assessment_weights", to="schools.subject")),
                ("term", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="assessment_weights", to="schools.term")),
            ],
            options={"ordering": ["assessment_type"]},
        ),
        migrations.AddConstraint(model_name="reportcardassessmentweight", constraint=models.UniqueConstraint(fields=("school", "class_group", "term", "subject", "assessment_type"), name="uniq_report_assessment_weight")),
        migrations.AddConstraint(model_name="reportcardassessmentweight", constraint=models.CheckConstraint(condition=models.Q(("weight_percentage__gt", 0), ("weight_percentage__lte", 100)), name="report_assess_weight_valid")),
        migrations.CreateModel(
            name="ReportCardTranscriptSignature",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("payload_hash", models.CharField(max_length=64)),
                ("signature", models.CharField(max_length=64)),
                ("algorithm", models.CharField(default="HMAC-SHA256", max_length=24)),
                ("signed_at", models.DateTimeField(auto_now_add=True)),
                ("report_card", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="transcript_signature", to="schools.reportcard")),
                ("signed_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="signed_transcripts", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-signed_at"], "verbose_name": "digitally signed transcript"},
        ),
    ]
