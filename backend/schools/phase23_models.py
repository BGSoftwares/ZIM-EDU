from django.conf import settings
from django.db import models
from django.db.models import Q


class ReportCardAssessmentWeight(models.Model):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="report_card_assessment_weights")
    class_group = models.ForeignKey("schools.ClassGroup", on_delete=models.CASCADE, related_name="assessment_weights")
    term = models.ForeignKey("schools.Term", on_delete=models.CASCADE, related_name="assessment_weights")
    subject = models.ForeignKey("schools.Subject", on_delete=models.CASCADE, related_name="assessment_weights")
    assessment_type = models.CharField(max_length=12, choices=[
        ("practice", "Practice"), ("quiz", "Quiz"), ("test", "Test"), ("exam", "Examination")
    ])
    weight_percentage = models.DecimalField(max_digits=5, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["assessment_type"]
        constraints = [
            models.UniqueConstraint(fields=["school", "class_group", "term", "subject", "assessment_type"], name="uniq_report_assessment_weight"),
            models.CheckConstraint(condition=Q(weight_percentage__gt=0) & Q(weight_percentage__lte=100), name="report_assess_weight_valid"),
        ]

    def clean(self):
        if self.class_group_id and self.school_id and self.class_group.school_id != self.school_id:
            from django.core.exceptions import ValidationError
            raise ValidationError({"class_group": "Class must belong to this school."})
        if self.term_id and self.school_id and self.term.school_id != self.school_id:
            from django.core.exceptions import ValidationError
            raise ValidationError({"term": "Term must belong to this school."})
        if self.subject_id and self.school_id and self.subject.school_id != self.school_id:
            from django.core.exceptions import ValidationError
            raise ValidationError({"subject": "Subject must belong to this school."})


class ReportCardTranscriptSignature(models.Model):
    report_card = models.OneToOneField("schools.ReportCard", on_delete=models.PROTECT, related_name="transcript_signature")
    payload_hash = models.CharField(max_length=64)
    signature = models.CharField(max_length=64)
    algorithm = models.CharField(max_length=24, default="HMAC-SHA256")
    signed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="signed_transcripts")
    signed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-signed_at"]
        verbose_name = "digitally signed transcript"
