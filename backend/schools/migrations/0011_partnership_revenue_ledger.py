from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0010_billing_notifications"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="PartnershipAgreement",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("partner_name", models.CharField(max_length=180)),
                ("reference", models.CharField(blank=True, max_length=80)),
                ("share_percentage", models.DecimalField(decimal_places=2, max_digits=5)),
                ("starts_at", models.DateTimeField()),
                ("ends_at", models.DateTimeField(blank=True, null=True)),
                ("is_active", models.BooleanField(default=True)),
                ("notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("created_by", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_partnership_agreements", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="partnership_agreements", to="schools.school")),
            ],
            options={"ordering": ["-starts_at", "school__name"]},
        ),
        migrations.AddConstraint(model_name="partnershipagreement", constraint=models.CheckConstraint(condition=models.Q(("share_percentage__gte", 0), ("share_percentage__lte", 100)), name="partnership_share_pct_range")),
        migrations.AddConstraint(model_name="partnershipagreement", constraint=models.CheckConstraint(condition=models.Q(("ends_at__isnull", True), ("ends_at__gt", models.F("starts_at")), _connector="OR"), name="partnership_end_after_start")),
        migrations.AddConstraint(model_name="partnershipagreement", constraint=models.UniqueConstraint(condition=models.Q(("is_active", True)), fields=("school",), name="one_active_partnership_school")),
        migrations.CreateModel(
            name="RevenueAllocation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("partner_name", models.CharField(max_length=180)),
                ("currency", models.CharField(max_length=3)),
                ("gross_amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("partner_amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("platform_amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("agreement", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="allocations", to="schools.partnershipagreement")),
                ("created_by", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_revenue_allocations", to=settings.AUTH_USER_MODEL)),
                ("payment", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="revenue_allocation", to="schools.paymentrecord")),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="revenue_allocations", to="schools.school")),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.AddConstraint(model_name="revenueallocation", constraint=models.CheckConstraint(condition=models.Q(("gross_amount__gt", 0)), name="allocation_gross_positive")),
        migrations.AddConstraint(model_name="revenueallocation", constraint=models.CheckConstraint(condition=models.Q(("partner_amount__gte", 0)), name="allocation_partner_nonnegative")),
        migrations.AddConstraint(model_name="revenueallocation", constraint=models.CheckConstraint(condition=models.Q(("platform_amount__gte", 0)), name="allocation_platform_nonnegative")),
        migrations.AddConstraint(model_name="revenueallocation", constraint=models.CheckConstraint(condition=models.Q(("gross_amount", models.F("partner_amount") + models.F("platform_amount"))), name="allocation_amounts_reconcile")),
    ]
