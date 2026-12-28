from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class AssessmentQuestion(models.Model):
    class Type(models.TextChoices):
        MULTIPLE_CHOICE = "mcq", "Multiple choice"
        SHORT_ANSWER = "short", "Short answer"
        STRUCTURED = "structured", "Structured response"
        ESSAY = "essay", "Essay"

    class Difficulty(models.TextChoices):
        FOUNDATION = "foundation", "Foundation"
        STANDARD = "standard", "Standard"
        ADVANCED = "advanced", "Advanced"

    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="assessment_questions")
    subject = models.ForeignKey("schools.Subject", on_delete=models.PROTECT, related_name="assessment_questions")
    topic = models.ForeignKey("schools.Topic", null=True, blank=True, on_delete=models.SET_NULL, related_name="assessment_questions")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_assessment_questions")
    question_type = models.CharField(max_length=12, choices=Type.choices)
    prompt = models.TextField()
    options = models.JSONField(default=list, blank=True)
    correct_option = models.CharField(max_length=10, blank=True)
    answer_key = models.TextField(blank=True)
    explanation = models.TextField(blank=True)
    default_marks = models.PositiveSmallIntegerField(default=1)
    difficulty = models.CharField(max_length=12, choices=Difficulty.choices, default=Difficulty.STANDARD)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["subject__name", "created_at"]
        indexes = [models.Index(fields=["school", "subject", "question_type"], name="assess_q_school_subject_type")]

    def clean(self):
        if self.subject_id and self.school_id and self.subject.school_id != self.school_id:
            raise ValidationError({"subject": "Subject must belong to this school."})
        if self.topic_id and self.subject_id and self.topic.subject_id != self.subject_id:
            raise ValidationError({"topic": "Topic must belong to the selected subject."})
        if self.question_type == self.Type.MULTIPLE_CHOICE:
            if len(self.options or []) < 2:
                raise ValidationError({"options": "Multiple-choice questions need at least two options."})
            if not self.correct_option or not self.correct_option.isdigit() or int(self.correct_option) >= len(self.options):
                raise ValidationError({"correct_option": "Select a valid option index."})


class Assessment(models.Model):
    class Type(models.TextChoices):
        PRACTICE = "practice", "Practice"
        QUIZ = "quiz", "Quiz"
        TEST = "test", "Test"
        EXAM = "exam", "Examination"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CLOSED = "closed", "Closed"

    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="assessments")
    title = models.CharField(max_length=200)
    instructions = models.TextField(blank=True)
    assessment_type = models.CharField(max_length=12, choices=Type.choices, default=Type.TEST)
    subject = models.ForeignKey("schools.Subject", on_delete=models.PROTECT, related_name="assessments")
    grade = models.ForeignKey("schools.Grade", on_delete=models.PROTECT, related_name="assessments")
    class_group = models.ForeignKey("schools.ClassGroup", on_delete=models.PROTECT, related_name="assessments")
    academic_year = models.ForeignKey("schools.AcademicYear", on_delete=models.PROTECT, related_name="assessments")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_assessments")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True)
    opens_at = models.DateTimeField(null=True, blank=True)
    closes_at = models.DateTimeField(null=True, blank=True)
    duration_minutes = models.PositiveSmallIntegerField(default=60)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["school", "class_group", "status"], name="assess_school_class_status")]

    def clean(self):
        if self.subject_id and self.school_id and self.subject.school_id != self.school_id:
            raise ValidationError({"subject": "Subject must belong to this school."})
        if self.grade_id and self.school_id and self.grade.school_id != self.school_id:
            raise ValidationError({"grade": "Grade must belong to this school."})
        if self.class_group_id and self.school_id and self.class_group.school_id != self.school_id:
            raise ValidationError({"class_group": "Class must belong to this school."})
        if self.academic_year_id and self.school_id and self.academic_year.school_id != self.school_id:
            raise ValidationError({"academic_year": "Academic year must belong to this school."})
        if self.class_group_id and self.grade_id and self.class_group.grade_id != self.grade_id:
            raise ValidationError({"class_group": "Class must belong to the selected grade."})
        if self.class_group_id and self.academic_year_id and self.class_group.academic_year_id != self.academic_year_id:
            raise ValidationError({"class_group": "Class must belong to the selected academic year."})
        if self.opens_at and self.closes_at and self.closes_at <= self.opens_at:
            raise ValidationError({"closes_at": "Closing time must be after opening time."})


class AssessmentItem(models.Model):
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="items")
    question = models.ForeignKey(AssessmentQuestion, on_delete=models.PROTECT, related_name="assessment_items")
    sequence = models.PositiveSmallIntegerField(default=1)
    marks = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["sequence", "id"]
        constraints = [
            models.UniqueConstraint(fields=["assessment", "question"], name="uniq_assessment_question"),
            models.UniqueConstraint(fields=["assessment", "sequence"], name="uniq_assessment_sequence"),
        ]


class AssessmentAttempt(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In progress"
        SUBMITTED = "submitted", "Submitted"
        MARKED = "marked", "Marked"

    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="assessment_attempts")
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="attempts")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="assessment_attempts")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.IN_PROGRESS, db_index=True)
    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    score = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [models.UniqueConstraint(fields=["assessment", "student"], name="uniq_assessment_student_attempt")]
        indexes = [models.Index(fields=["school", "student", "status"], name="assess_attempt_student_status")]


class AssessmentResponse(models.Model):
    attempt = models.ForeignKey(AssessmentAttempt, on_delete=models.CASCADE, related_name="responses")
    item = models.ForeignKey(AssessmentItem, on_delete=models.PROTECT, related_name="responses")
    answer_text = models.TextField(blank=True)
    selected_option = models.CharField(max_length=10, blank=True)
    awarded_marks = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(blank=True)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="marked_assessment_responses")
    marked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["attempt", "item"], name="uniq_attempt_item_response")]
