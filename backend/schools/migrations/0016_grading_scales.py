from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("schools", "0015_report_cards")]

    operations = [
        migrations.CreateModel(
            name="GradingScale",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=100)),
                ("is_default", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="grading_scales", to="schools.school")),
            ],
            options={"ordering": ["name"]},
        ),
        migrations.AddConstraint(
            model_name="gradingscale",
            constraint=models.UniqueConstraint(fields=("school", "name"), name="uniq_school_grading_scale"),
        ),
        migrations.CreateModel(
            name="GradingBand",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("label", models.CharField(max_length=20)),
                ("minimum_percentage", models.DecimalField(decimal_places=2, max_digits=5)),
                ("maximum_percentage", models.DecimalField(decimal_places=2, max_digits=5)),
                ("description", models.CharField(blank=True, max_length=120)),
                ("is_passing", models.BooleanField(default=False)),
                ("scale", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="bands", to="schools.gradingscale")),
            ],
            options={"ordering": ["-minimum_percentage"]},
        ),
        migrations.AddConstraint(model_name="gradingband", constraint=models.UniqueConstraint(fields=("scale", "label"), name="uniq_grading_band_label")),
        migrations.AddConstraint(model_name="gradingband", constraint=models.CheckConstraint(condition=models.Q(("minimum_percentage__gte", 0)), name="grade_min_nonnegative")),
        migrations.AddConstraint(model_name="gradingband", constraint=models.CheckConstraint(condition=models.Q(("maximum_percentage__lte", 100)), name="grade_max_lte_100")),
        migrations.AddConstraint(model_name="gradingband", constraint=models.CheckConstraint(condition=models.Q(("maximum_percentage__gte", models.F("minimum_percentage"))), name="grade_range_valid")),
    ]
