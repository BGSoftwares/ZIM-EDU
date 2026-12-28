from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class SubscriptionPlan(models.Model):
    class Interval(models.TextChoices):
        MONTHLY = "monthly", "Monthly"
        ANNUAL = "annual", "Annual"

    code = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    currency = models.CharField(max_length=3, default="USD")
    price = models.DecimalField(max_digits=12, decimal_places=2)
    billing_interval = models.CharField(max_length=12, choices=Interval.choices, default=Interval.MONTHLY)
    max_students = models.PositiveIntegerField(null=True, blank=True, help_text="Leave blank for unlimited.")
    features = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["price", "name"]
        constraints = [
            models.CheckConstraint(condition=Q(price__gte=0), name="billing_plan_price_nonnegative"),
        ]

    def __str__(self):
        return f"{self.name} ({self.currency} {self.price})"


class SchoolSubscription(models.Model):
    class Status(models.TextChoices):
        TRIALING = "trialing", "Trialing"
        ACTIVE = "active", "Active"
        PAST_DUE = "past_due", "Past due"
        CANCELED = "canceled", "Canceled"
        EXPIRED = "expired", "Expired"

    school = models.ForeignKey("schools.School", on_delete=models.PROTECT, related_name="subscriptions")
    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.TRIALING, db_index=True)
    starts_at = models.DateTimeField(default=timezone.now)
    ends_at = models.DateTimeField(null=True, blank=True)
    auto_renew = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="created_school_subscriptions")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-starts_at"]
        indexes = [models.Index(fields=["school", "status"], name="billing_school_status_idx")]
        constraints = [
            models.UniqueConstraint(fields=["school"], condition=Q(status__in=["trialing", "active", "past_due"]), name="one_current_subscription_school"),
            models.CheckConstraint(condition=Q(ends_at__isnull=True) | Q(ends_at__gt=models.F("starts_at")), name="subscription_end_after_start"),
        ]

    def __str__(self):
        return f"{self.school} — {self.plan} ({self.status})"


class SchoolInvoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ISSUED = "issued", "Issued"
        PAID = "paid", "Paid"
        VOID = "void", "Void"

    school = models.ForeignKey("schools.School", on_delete=models.PROTECT, related_name="invoices")
    subscription = models.ForeignKey(SchoolSubscription, null=True, blank=True, on_delete=models.SET_NULL, related_name="invoices")
    number = models.CharField(max_length=40, unique=True)
    currency = models.CharField(max_length=3, default="USD")
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    tax = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    due_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(subtotal__gte=0), name="invoice_subtotal_nonnegative"),
            models.CheckConstraint(condition=Q(tax__gte=0), name="invoice_tax_nonnegative"),
            models.CheckConstraint(condition=Q(total__gte=0), name="invoice_total_nonnegative"),
        ]

    def __str__(self):
        return self.number


class PaymentRecord(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCEEDED = "succeeded", "Succeeded"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    invoice = models.ForeignKey(SchoolInvoice, on_delete=models.PROTECT, related_name="payments")
    provider = models.CharField(max_length=40)
    provider_reference = models.CharField(max_length=120, unique=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="verified_school_payments")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="payment_amount_positive")]


class BillingNotification(models.Model):
    class EventType(models.TextChoices):
        RENEWAL_30_DAY = "renewal_30_day", "Subscription ends within 30 days"
        RENEWAL_7_DAY = "renewal_7_day", "Subscription ends within 7 days"
        RENEWAL_1_DAY = "renewal_1_day", "Subscription ends within 1 day"
        SUBSCRIPTION_EXPIRED = "subscription_expired", "Subscription has expired"

    class EmailStatus(models.TextChoices):
        NOT_CONFIGURED = "not_configured", "Email not configured"
        SENT = "sent", "Email sent"
        FAILED = "failed", "Email delivery failed"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="billing_notifications")
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="billing_notifications")
    subscription = models.ForeignKey(SchoolSubscription, on_delete=models.CASCADE, related_name="notifications")
    event_type = models.CharField(max_length=32, choices=EventType.choices)
    title = models.CharField(max_length=180)
    message = models.TextField()
    idempotency_key = models.CharField(max_length=180, unique=True)
    read_at = models.DateTimeField(null=True, blank=True)
    email_status = models.CharField(max_length=20, choices=EmailStatus.choices, default=EmailStatus.NOT_CONFIGURED)
    email_sent_at = models.DateTimeField(null=True, blank=True)
    email_error = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "read_at", "created_at"], name="billing_notice_user_read"),
            models.Index(fields=["school", "created_at"], name="billing_notice_school_date"),
        ]

    def __str__(self):
        return f"{self.title} — {self.school.name}"
