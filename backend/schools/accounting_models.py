from django.conf import settings
from django.db import models
from django.db.models import Q


class SchoolCashbookEntry(models.Model):
    class Direction(models.TextChoices):
        INCOME = "income", "Income"
        EXPENSE = "expense", "Expense"

    school = models.ForeignKey("schools.School", on_delete=models.PROTECT, related_name="cashbook_entries")
    direction = models.CharField(max_length=8, choices=Direction.choices, db_index=True)
    category = models.CharField(max_length=40)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, db_index=True)
    transaction_date = models.DateField(db_index=True)
    reference = models.CharField(max_length=100, blank=True)
    description = models.CharField(max_length=500)
    reversal_of = models.OneToOneField("self", null=True, blank=True, on_delete=models.PROTECT, related_name="reversal")
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="school_cashbook_entries")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-transaction_date", "-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="cashbook_amount_positive"),
            models.UniqueConstraint(fields=["school", "reference"], condition=~Q(reference=""), name="cashbook_school_reference_unique"),
        ]
        indexes = [
            models.Index(fields=["school", "transaction_date"], name="cashbook_school_date_idx"),
            models.Index(fields=["school", "direction", "currency"], name="cashbook_school_dir_ccy"),
        ]

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValueError("Cashbook entries are immutable; create a reversal instead.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Cashbook entries cannot be deleted; create a reversal instead.")

    def __str__(self):
        return f"{self.school.name} — {self.direction} {self.currency} {self.amount}"
