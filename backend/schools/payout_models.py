from django.conf import settings
from django.db import models
from django.db.models import Q


class PartnerPayout(models.Model):
    class Status(models.TextChoices):
        REQUESTED = "requested", "Awaiting approval"
        APPROVED = "approved", "Approved for payment"
        PAID = "paid", "Paid"
        REJECTED = "rejected", "Rejected"

    partner_name = models.CharField(max_length=180, db_index=True)
    currency = models.CharField(max_length=3, db_index=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    payout_method = models.CharField(max_length=40)
    destination_label = models.CharField(max_length=120, blank=True, help_text="Non-sensitive label only; do not store full account or wallet credentials.")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.REQUESTED, db_index=True)
    payment_reference = models.CharField(max_length=120, unique=True, null=True, blank=True)
    rejection_reason = models.CharField(max_length=500, blank=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="requested_partner_payouts")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="approved_partner_payouts")
    paid_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="completed_partner_payouts")
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    rejected_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="partner_payout_amount_positive")]

    def __str__(self):
        return f"{self.partner_name} — {self.currency} {self.amount} ({self.status})"


class PartnerPayoutEvent(models.Model):
    class EventType(models.TextChoices):
        REQUESTED = "requested", "Payout requested"
        APPROVED = "approved", "Payout approved"
        PAID = "paid", "Payout marked paid"
        REJECTED = "rejected", "Payout rejected"

    payout = models.ForeignKey(PartnerPayout, on_delete=models.PROTECT, related_name="events")
    event_type = models.CharField(max_length=12, choices=EventType.choices)
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="partner_payout_events")
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValueError("Payout audit events are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Payout audit events cannot be deleted.")
