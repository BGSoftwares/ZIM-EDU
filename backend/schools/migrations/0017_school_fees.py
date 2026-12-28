from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("schools", "0016_grading_scales"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(name="FeeSchedule", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("name", models.CharField(max_length=140)), ("currency", models.CharField(default="USD", max_length=3)),
            ("is_active", models.BooleanField(default=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("academic_year", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="fee_schedules", to="schools.academicyear")),
            ("class_group", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="fee_schedules", to="schools.classgroup")),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_fee_schedules", to=settings.AUTH_USER_MODEL)),
            ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="fee_schedules", to="schools.school")),
            ("term", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="fee_schedules", to="schools.term")),
        ], options={"ordering": ["class_group__name", "name"]}),
        migrations.AddConstraint(model_name="feeschedule", constraint=models.UniqueConstraint(fields=("school", "term", "class_group", "name"), name="uniq_fee_schedule_class_term_name")),
        migrations.CreateModel(name="FeeScheduleItem", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("description", models.CharField(max_length=160)), ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
            ("schedule", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="items", to="schools.feeschedule")),
        ], options={"ordering": ["id"]}),
        migrations.AddConstraint(model_name="feescheduleitem", constraint=models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="fee_schedule_item_positive")),
        migrations.CreateModel(name="LearnerFeeInvoice", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("number", models.CharField(max_length=48, unique=True)), ("currency", models.CharField(max_length=3)),
            ("total", models.DecimalField(decimal_places=2, max_digits=12)), ("status", models.CharField(choices=[("issued", "Issued"), ("partially_paid", "Partially paid"), ("paid", "Paid"), ("void", "Void")], db_index=True, default="issued", max_length=16)),
            ("issued_at", models.DateTimeField(auto_now_add=True)), ("due_at", models.DateField(blank=True, null=True)),
            ("academic_year", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="fee_invoices", to="schools.academicyear")),
            ("class_group", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="fee_invoices", to="schools.classgroup")),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="generated_fee_invoices", to=settings.AUTH_USER_MODEL)),
            ("schedule", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="invoices", to="schools.feeschedule")),
            ("school", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="learner_fee_invoices", to="schools.school")),
            ("student", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="learner_fee_invoices", to=settings.AUTH_USER_MODEL)),
            ("term", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="fee_invoices", to="schools.term")),
        ], options={"ordering": ["-issued_at"]}),
        migrations.AddConstraint(model_name="learnerfeeinvoice", constraint=models.UniqueConstraint(fields=("student", "term"), name="uniq_learner_fee_invoice_term")),
        migrations.AddConstraint(model_name="learnerfeeinvoice", constraint=models.CheckConstraint(condition=models.Q(("total__gt", 0)), name="learner_fee_invoice_total_positive")),
        migrations.AddIndex(model_name="learnerfeeinvoice", index=models.Index(fields=["school", "status", "term"], name="fee_invoice_school_term")),
        migrations.CreateModel(name="LearnerFeeInvoiceItem", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("description", models.CharField(max_length=160)), ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
            ("invoice", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="items", to="schools.learnerfeeinvoice")),
        ], options={"ordering": ["id"]}),
        migrations.AddConstraint(model_name="learnerfeeinvoiceitem", constraint=models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="fee_invoice_item_positive")),
        migrations.CreateModel(name="LearnerFeePayment", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("provider", models.CharField(default="ecocash", max_length=24)), ("provider_reference", models.CharField(max_length=120, unique=True)),
            ("amount", models.DecimalField(decimal_places=2, max_digits=12)), ("currency", models.CharField(max_length=3)),
            ("status", models.CharField(choices=[("pending", "Pending verification"), ("verified", "Verified"), ("rejected", "Rejected")], db_index=True, default="pending", max_length=12)),
            ("reviewed_at", models.DateTimeField(blank=True, null=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("invoice", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="payments", to="schools.learnerfeeinvoice")),
            ("reviewed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="reviewed_fee_payments", to=settings.AUTH_USER_MODEL)),
            ("submitted_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="submitted_fee_payments", to=settings.AUTH_USER_MODEL)),
        ], options={"ordering": ["-created_at"]}),
        migrations.AddConstraint(model_name="learnerfeepayment", constraint=models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="learner_fee_payment_positive")),
        migrations.AddIndex(model_name="learnerfeepayment", index=models.Index(fields=["invoice", "status"], name="fee_payment_invoice_status")),
    ]
