from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0005_mfaloginchallenge"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="mfa_pending_secret_created_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
