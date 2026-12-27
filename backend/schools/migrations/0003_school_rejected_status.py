from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("schools", "0002_school_approved_by")]
    operations = [
        migrations.AlterField(
            model_name="school",
            name="status",
            field=models.CharField(
                choices=[
                    ("pending", "Pending approval"),
                    ("approved", "Approved"),
                    ("suspended", "Suspended"),
                    ("rejected", "Rejected"),
                ],
                db_index=True,
                default="pending",
                max_length=16,
            ),
        ),
    ]
