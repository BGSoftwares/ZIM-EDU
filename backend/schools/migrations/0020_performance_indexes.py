from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0019_learner_progression_decisions"),
    ]

    operations = [
        migrations.AddIndex(
            model_name="enrollment",
            index=models.Index(fields=["school", "class_group", "status"], name="enrol_school_class_status"),
        ),
        migrations.AddIndex(
            model_name="attendancesession",
            index=models.Index(fields=["school", "class_group", "session_date"], name="att_school_class_date"),
        ),
        migrations.AddIndex(
            model_name="attendancerecord",
            index=models.Index(fields=["school", "session", "status"], name="att_school_session_status"),
        ),
        migrations.AddIndex(
            model_name="learnerfeepayment",
            index=models.Index(fields=["invoice", "status", "created_at"], name="fee_pay_invoice_status_date"),
        ),
    ]
