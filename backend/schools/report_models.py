from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class ReportCard(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="report_cards")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="report_cards")
    class_group = models.ForeignKey("schools.ClassGroup", on_delete=models.PROTECT, related_name="report_cards")
    academic_year = models.ForeignKey("schools.AcademicYear", on_delete=models.PROTECT, related_name="report_cards")
    term = models.ForeignKey("schools.Term", on_delete=models.PROTECT, related_name="report_cards")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True)
    teacher_comment = models.TextField(blank=True)
    headmaster_comment = models.TextField(blank=True)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="published_report_cards")
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["student__last_name", "student__first_name"]
        constraints = [
            models.UniqueConstraint(fields=["student", "term"], name="uniq_report_card_student_term"),
        ]
        indexes = [
            models.Index(fields=["school", "class_group", "term", "status"], name="report_school_class_term"),
        ]

    def clean(self):
        if self.class_group_id and self.school_id and self.class_group.school_id != self.school_id:
            raise ValidationError({"class_group": "Class must belong to this school."})
        if self.term_id and self.academic_year_id and self.term.academic_year_id != self.academic_year_id:
            raise models.ValidationError({"term": "Term must belong to the selected academic year."})
        if self.student_id and self.class_group_id:
            from .academic_models import Enrollment
            if not Enrollment.objects.filter(
                school_id=self.school_id, student_id=self.student_id,
                class_group_id=self.class_group_id, status=Enrollment.Status.ACTIVE,
            ).exists():
                raise models.ValidationError({"student": "Learner must be actively enrolled in this class."})


class ReportCardSubjectResult(models.Model):
    report_card = models.ForeignKey(ReportCard, on_delete=models.CASCADE, related_name="subject_results")
    subject = models.ForeignKey("schools.Subject", on_delete=models.PROTECT, related_name="report_card_results")
    marks_obtained = models.DecimalField(max_digits=7, decimal_places=2)
    maximum_marks = models.DecimalField(max_digits=7, decimal_places=2, default=100)
    teacher_remarks = models.CharField(max_length=500, blank=True)
    entered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="entered_report_card_results")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["subject__name"]
        constraints = [
            models.UniqueConstraint(fields=["report_card", "subject"], name="uniq_report_card_subject"),
            models.CheckConstraint(condition=Q(marks_obtained__gte=0), name="report_marks_nonnegative"),
            models.CheckConstraint(condition=Q(maximum_marks__gt=0), name="report_max_marks_positive"),
            models.CheckConstraint(condition=Q(marks_obtained__lte=models.F("maximum_marks")), name="report_marks_within_max"),
        ]
