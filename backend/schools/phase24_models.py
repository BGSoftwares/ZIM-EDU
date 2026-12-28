from django.conf import settings
from django.db import models


class LearnerProgressionDecision(models.Model):
    class Decision(models.TextChoices):
        GRADUATE = "graduate", "Graduate"
        REPEAT = "repeat", "Repeat year"

    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="learner_progression_decisions")
    source_enrollment = models.OneToOneField("schools.Enrollment", on_delete=models.PROTECT, related_name="progression_decision")
    target_class = models.ForeignKey("schools.ClassGroup", null=True, blank=True, on_delete=models.PROTECT, related_name="progression_decisions")
    decision = models.CharField(max_length=12, choices=Decision.choices)
    effective_on = models.DateField()
    reason = models.CharField(max_length=500, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="learner_progression_decisions")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["school", "decision", "effective_on"], name="school_prog_decision_idx")]

    def __str__(self):
        return f"{self.get_decision_display()} — enrolment {self.source_enrollment_id}"
