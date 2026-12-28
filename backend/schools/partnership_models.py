from decimal import Decimal
from django.conf import settings
from django.db import models
from django.db.models import F, Q


class PartnershipAgreement(models.Model):
    school = models.ForeignKey("schools.School", on_delete=models.PROTECT, related_name="partnership_agreements")
    partner_name = models.CharField(max_length=180)
    reference = models.CharField(max_length=80, blank=True)
    share_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="created_partnership_agreements")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-starts_at", "school__name"]
        constraints = [
            models.CheckConstraint(condition=Q(share_percentage__gte=0) & Q(share_percentage__lte=100), name="partnership_share_pct_range"),
            models.CheckConstraint(condition=Q(ends_at__isnull=True) | Q(ends_at__gt=F("starts_at")), name="partnership_end_after_start"),
            models.UniqueConstraint(fields=["school"], condition=Q(is_active=True), name="one_active_partnership_school"),
        ]

    def __str__(self):
        return f"{self.partner_name} — {self.school.name}"


class RevenueAllocation(models.Model):
    payment = models.OneToOneField("schools.PaymentRecord", on_delete=models.PROTECT, related_name="revenue_allocation")
    school = models.ForeignKey("schools.School", on_delete=models.PROTECT, related_name="revenue_allocations")
    agreement = models.ForeignKey(PartnershipAgreement, on_delete=models.PROTECT, related_name="allocations")
    partner_name = models.CharField(max_length=180)
    currency = models.CharField(max_length=3)
    gross_amount = models.DecimalField(max_digits=12, decimal_places=2)
    partner_amount = models.DecimalField(max_digits=12, decimal_places=2)
    platform_amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="created_revenue_allocations")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(gross_amount__gt=0), name="allocation_gross_positive"),
            models.CheckConstraint(condition=Q(partner_amount__gte=0), name="allocation_partner_nonnegative"),
            models.CheckConstraint(condition=Q(platform_amount__gte=0), name="allocation_platform_nonnegative"),
            models.CheckConstraint(condition=Q(partner_amount__add=F("platform_amount")) if False else Q(gross_amount=F("partner_amount") + F("platform_amount")), name="allocation_amounts_reconcile"),
        ]

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValueError("Revenue allocation records are immutable.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Revenue allocation records cannot be deleted.")

    def __str__(self):
        return f"{self.school.name} — {self.currency} {self.gross_amount}"
