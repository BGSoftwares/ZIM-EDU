from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0009_payment_verifier"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="BillingNotification",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("event_type", models.CharField(choices=[("renewal_30_day", "Subscription ends within 30 days"), ("renewal_7_day", "Subscription ends within 7 days"), ("renewal_1_day", "Subscription ends within 1 day"), ("subscription_expired", "Subscription has expired")], max_length=32)),
                ("title", models.CharField(max_length=180)),
                ("message", models.TextField()),
                ("idempotency_key", models.CharField(max_length=180, unique=True)),
                ("read_at", models.DateTimeField(blank=True, null=True)),
                ("email_status", models.CharField(choices=[("not_configured", "Email not configured"), ("sent", "Email sent"), ("failed", "Email delivery failed")], default="not_configured", max_length=20)),
                ("email_sent_at", models.DateTimeField(blank=True, null=True)),
                ("email_error", models.CharField(blank=True, max_length=240)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="billing_notifications", to="schools.school")),
                ("subscription", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="notifications", to="schools.schoolsubscription")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="billing_notifications", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddIndex(
            model_name="billingnotification",
            index=models.Index(fields=["user", "read_at", "created_at"], name="billing_notice_user_read"),
        ),
        migrations.AddIndex(
            model_name="billingnotification",
            index=models.Index(fields=["school", "created_at"], name="billing_notice_school_date"),
        ),
    ]
