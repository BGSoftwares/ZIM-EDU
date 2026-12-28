from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class GradingScale(models.Model):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="grading_scales")
    name = models.CharField(max_length=100)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["school", "name"], name="uniq_school_grading_scale"),
        ]

    def __str__(self):
        return f"{self.school}: {self.name}"

    def save(self, *args, **kwargs):
        if self.is_default:
            type(self).objects.filter(school=self.school, is_default=True).exclude(pk=self.pk).update(is_default=False)
        super().save(*args, **kwargs)


class GradingBand(models.Model):
    scale = models.ForeignKey(GradingScale, on_delete=models.CASCADE, related_name="bands")
    label = models.CharField(max_length=20)
    minimum_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    maximum_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    description = models.CharField(max_length=120, blank=True)
    is_passing = models.BooleanField(default=False)

    class Meta:
        ordering = ["-minimum_percentage"]
        constraints = [
            models.UniqueConstraint(fields=["scale", "label"], name="uniq_grading_band_label"),
            models.CheckConstraint(condition=Q(minimum_percentage__gte=0), name="grade_min_nonnegative"),
            models.CheckConstraint(condition=Q(maximum_percentage__lte=100), name="grade_max_lte_100"),
            models.CheckConstraint(condition=Q(maximum_percentage__gte=models.F("minimum_percentage")), name="grade_range_valid"),
        ]

    def clean(self):
        if self.scale_id and GradingBand.objects.filter(
            scale_id=self.scale_id,
            minimum_percentage__lte=self.maximum_percentage,
            maximum_percentage__gte=self.minimum_percentage,
        ).exclude(pk=self.pk).exists():
            raise ValidationError("Grading bands cannot overlap.")
