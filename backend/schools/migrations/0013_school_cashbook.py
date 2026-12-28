from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0012_partner_payouts"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SchoolCashbookEntry",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("direction", models.CharField(choices=[("income", "Income"), ("expense", "Expense")], db_index=True, max_length=8)),
                ("category", models.CharField(max_length=40)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
                ("currency", models.CharField(db_index=True, max_length=3)),
                ("transaction_date", models.DateField(db_index=True)),
                ("reference", models.CharField(blank=True, max_length=100)),
                ("description", models.CharField(max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("reversal_of", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="reversal", to="schools.schoolcashbookentry")),
                ("recorded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="school_cashbook_entries", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="cashbook_entries", to="schools.school")),
            ],
            options={"ordering": ["-transaction_date", "-created_at"]},
        ),
        migrations.AddConstraint(model_name="schoolcashbookentry", constraint=models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="cashbook_amount_positive")),
        migrations.AddConstraint(model_name="schoolcashbookentry", constraint=models.UniqueConstraint(condition=models.Q(("reference", ""), _negated=True), fields=("school", "reference"), name="cashbook_school_reference_unique")),
        migrations.AddIndex(model_name="schoolcashbookentry", index=models.Index(fields=["school", "transaction_date"], name="cashbook_school_date_idx")),
        migrations.AddIndex(model_name="schoolcashbookentry", index=models.Index(fields=["school", "direction", "currency"], name="cashbook_school_dir_ccy")),
    ]
