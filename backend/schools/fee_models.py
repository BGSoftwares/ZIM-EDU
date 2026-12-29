from django.conf import settings
from django.db import models
from django.db.models import Q


class FeeSchedule(models.Model):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="fee_schedules")
    academic_year = models.ForeignKey("schools.AcademicYear", on_delete=models.PROTECT, related_name="fee_schedules")
    term = models.ForeignKey("schools.Term", on_delete=models.PROTECT, related_name="fee_schedules")
    class_group = models.ForeignKey("schools.ClassGroup", on_delete=models.PROTECT, related_name="fee_schedules")
    name = models.CharField(max_length=140)
    currency = models.CharField(max_length=3, default="USD")
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_fee_schedules")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["class_group__name", "name"]
        constraints = [models.UniqueConstraint(fields=["school", "term", "class_group", "name"], name="uniq_fee_schedule_class_term_name")]

    def __str__(self):
        return f"{self.name} — {self.class_group}"


class FeeScheduleItem(models.Model):
    schedule = models.ForeignKey(FeeSchedule, on_delete=models.CASCADE, related_name="items")
    description = models.CharField(max_length=160)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["id"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="fee_schedule_item_positive")]


class LearnerFeeInvoice(models.Model):
    class Status(models.TextChoices):
        ISSUED = "issued", "Issued"
        PARTIAL = "partially_paid", "Partially paid"
        PAID = "paid", "Paid"
        VOID = "void", "Void"

    school = models.ForeignKey("schools.School", on_delete=models.PROTECT, related_name="learner_fee_invoices")
    schedule = models.ForeignKey(FeeSchedule, on_delete=models.PROTECT, related_name="invoices")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="learner_fee_invoices")
    class_group = models.ForeignKey("schools.ClassGroup", on_delete=models.PROTECT, related_name="fee_invoices")
    academic_year = models.ForeignKey("schools.AcademicYear", on_delete=models.PROTECT, related_name="fee_invoices")
    term = models.ForeignKey("schools.Term", on_delete=models.PROTECT, related_name="fee_invoices")
    number = models.CharField(max_length=48, unique=True)
    currency = models.CharField(max_length=3)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ISSUED, db_index=True)
    issued_at = models.DateTimeField(auto_now_add=True)
    due_at = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="generated_fee_invoices")

    class Meta:
        ordering = ["-issued_at"]
        constraints = [models.UniqueConstraint(fields=["student", "term"], name="uniq_learner_fee_invoice_term"), models.CheckConstraint(condition=Q(total__gt=0), name="learner_fee_invoice_total_positive")]
        indexes = [models.Index(fields=["school", "status", "term"], name="fee_invoice_school_term")]

    def __str__(self):
        return self.number


class LearnerFeeInvoiceItem(models.Model):
    invoice = models.ForeignKey(LearnerFeeInvoice, on_delete=models.CASCADE, related_name="items")
    description = models.CharField(max_length=160)
    amount = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        ordering = ["id"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="fee_invoice_item_positive")]


class LearnerFeePayment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending verification"
        VERIFIED = "verified", "Verified"
        REJECTED = "rejected", "Rejected"

    invoice = models.ForeignKey(LearnerFeeInvoice, on_delete=models.PROTECT, related_name="payments")
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="submitted_fee_payments")
    provider = models.CharField(max_length=24, default="ecocash")
    provider_reference = models.CharField(max_length=120, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_fee_payments")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="learner_fee_payment_positive")]
        indexes = [
            models.Index(fields=["invoice", "status"], name="fee_payment_invoice_status"),
            models.Index(fields=["invoice", "status", "created_at"], name="fee_pay_invoice_status_date"),
        ]
