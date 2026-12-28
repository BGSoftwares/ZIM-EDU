from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0011_partnership_revenue_ledger"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="PartnerPayout",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("partner_name", models.CharField(db_index=True, max_length=180)),
                ("currency", models.CharField(db_index=True, max_length=3)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("payout_method", models.CharField(max_length=40)),
                ("destination_label", models.CharField(blank=True, help_text="Non-sensitive label only; do not store full account or wallet credentials.", max_length=120)),
                ("status", models.CharField(choices=[("requested", "Awaiting approval"), ("approved", "Approved for payment"), ("paid", "Paid"), ("rejected", "Rejected")], db_index=True, default="requested", max_length=12)),
                ("payment_reference", models.CharField(blank=True, max_length=120, null=True, unique=True)),
                ("rejection_reason", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("paid_at", models.DateTimeField(blank=True, null=True)),
                ("rejected_at", models.DateTimeField(blank=True, null=True)),
                ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="approved_partner_payouts", to=settings.AUTH_USER_MODEL)),
                ("paid_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="completed_partner_payouts", to=settings.AUTH_USER_MODEL)),
                ("requested_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="requested_partner_payouts", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(model_name="partnerpayout", constraint=models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="partner_payout_amount_positive")),
        migrations.CreateModel(
            name="PartnerPayoutEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("event_type", models.CharField(choices=[("requested", "Payout requested"), ("approved", "Payout approved"), ("paid", "Payout marked paid"), ("rejected", "Payout rejected")], max_length=12)),
                ("note", models.CharField(blank=True, max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("performed_by", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="partner_payout_events", to=settings.AUTH_USER_MODEL)),
                ("payout", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="events", to="schools.partnerpayout")),
            ],
            options={"ordering": ["created_at", "id"]},
        ),
    ]
