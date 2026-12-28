from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q

from .academic_models import SchoolScopedModel


class Question(SchoolScopedModel):
    class Type(models.TextChoices):
        MULTIPLE_CHOICE = "multiple_choice", "Multiple choice"
        TRUE_FALSE = "true_false", "True or false"
        SHORT_ANSWER = "short_answer", "Short answer"
        ESSAY = "essay", "Essay / structured response"

    class Difficulty(models.TextChoices):
        FOUNDATION = "foundation", "Foundation"
        STANDARD = "standard", "Standard"
        CHALLENGE = "challenge", "Challenge"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        ARCHIVED = "archived", "Archived"

    subject = models.ForeignKey("schools.Subject", on_delete=models.PROTECT, related_name="assessment_questions")
    topic = models.ForeignKey("schools.Topic", null=True, blank=True, on_delete=models.SET_NULL, related_name="assessment_questions")
    grade = models.ForeignKey("schools.Grade", null=True, blank=True, on_delete=models.SET_NULL, related_name="assessment_questions")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_assessment_questions")
    question_type = models.CharField(max_length=24, choices=Type.choices)
    difficulty = models.CharField(max_length=16, choices=Difficulty.choices, default=Difficulty.STANDARD)
    prompt = models.TextField()
    options = models.JSONField(default=list, blank=True)
    answer_key = models.JSONField(default=dict, blank=True)
    explanation = models.TextField(blank=True)
    default_marks = models.DecimalField(max_digits=7, decimal_places=2, default=1)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True)

    class Meta:
        ordering = ["subject__name", "topic__sequence", "id"]
        indexes = [
            models.Index(fields=["school", "subject", "status"], name="question_school_subject_status"),
            models.Index(fields=["school", "grade", "difficulty"], name="question_school_grade_diff"),
        ]

    def clean(self):
        if self.default_marks <= 0:
            raise ValidationError({"default_marks": "Marks must be greater than zero."})
        if self.topic_id and self.topic.subject_id != self.subject_id:
            raise ValidationError({"topic": "The topic must belong to the selected subject."})


class Assessment(SchoolScopedModel):
    class Kind(models.TextChoices):
        CLASS_TEST = "class_test", "Class test"
        HOMEWORK = "homework", "Homework"
        MOCK_EXAM = "mock_exam", "Mock examination"
        PRACTICE = "practice", "Practice"
        EXAMINATION = "examination", "Examination"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        CLOSED = "closed", "Closed"
        ARCHIVED = "archived", "Archived"

    title = models.CharField(max_length=200)
    instructions = models.TextField(blank=True)
    subject = models.ForeignKey("schools.Subject", on_delete=models.PROTECT, related_name="assessments")
    grade = models.ForeignKey("schools.Grade", on_delete=models.PROTECT, related_name="assessments")
    class_group = models.ForeignKey("schools.ClassGroup", on_delete=models.PROTECT, related_name="assessments")
    academic_year = models.ForeignKey("schools.AcademicYear", on_delete=models.PROTECT, related_name="assessments")
    term = models.ForeignKey("schools.Term", null=True, blank=True, on_delete=models.SET_NULL, related_name="assessments")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_assessments")
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.CLASS_TEST)
    duration_minutes = models.PositiveSmallIntegerField(null=True, blank=True)
    max_attempts = models.PositiveSmallIntegerField(default=1)
    opens_at = models.DateTimeField(null=True, blank=True)
    closes_at = models.DateTimeField(null=True, blank=True)
    total_marks = models.DecimalField(max_digits=8, decimal_places=2, default=0)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["school", "class_group", "status"], name="assessment_school_class_status"),
            models.Index(fields=["school", "subject", "created_at"], name="assessment_school_subject_date"),
        ]

    def clean(self):
        if self.class_group_id and self.grade_id and self.class_group.grade_id != self.grade_id:
            raise ValidationError({"grade": "The grade must match the selected class."})
        if self.class_group_id and self.academic_year_id and self.class_group.academic_year_id != self.academic_year_id:
            raise ValidationError({"academic_year": "The academic year must match the selected class."})
        if self.opens_at and self.closes_at and self.closes_at <= self.opens_at:
            raise ValidationError({"closes_at": "The closing time must be after the opening time."})
        if self.max_attempts < 1:
            raise ValidationError({"max_attempts": "At least one attempt must be allowed."})


class AssessmentQuestion(models.Model):
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="items")
    question = models.ForeignKey(Question, on_delete=models.PROTECT, related_name="assessment_uses")
    position = models.PositiveSmallIntegerField()
    marks = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)

    class Meta:
        ordering = ["position", "id"]
        constraints = [
            models.UniqueConstraint(fields=["assessment", "question"], name="uniq_assessment_question"),
            models.UniqueConstraint(fields=["assessment", "position"], name="uniq_assessment_position"),
        ]

    def clean(self):
        if self.question_id and self.assessment_id and self.question.school_id != self.assessment.school_id:
            raise ValidationError({"question": "The question must belong to the same school as the assessment."})
        if self.marks is not None and self.marks <= 0:
            raise ValidationError({"marks": "Question marks must be greater than zero."})


class AssessmentAttempt(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "In progress"
        SUBMITTED = "submitted", "Submitted"
        MARKED = "marked", "Marked"

    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="assessment_attempts")
    assessment = models.ForeignKey(Assessment, on_delete=models.PROTECT, related_name="attempts")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="assessment_attempts")
    attempt_number = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.IN_PROGRESS, db_index=True)
    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)
    marked_at = models.DateTimeField(null=True, blank=True)
    score = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    feedback = models.TextField(blank=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(fields=["assessment", "student", "attempt_number"], name="uniq_assessment_student_attempt"),
        ]
        indexes = [models.Index(fields=["school", "student", "status"], name="attempt_school_student_status")]


class AssessmentResponse(models.Model):
    attempt = models.ForeignKey(AssessmentAttempt, on_delete=models.CASCADE, related_name="responses")
    assessment_question = models.ForeignKey(AssessmentQuestion, on_delete=models.PROTECT, related_name="responses")
    answer = models.JSONField(default=dict, blank=True)
    awarded_marks = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    marker_feedback = models.TextField(blank=True)
    auto_marked = models.BooleanField(default=False)
    marked_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="marked_assessment_responses")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["attempt", "assessment_question"], name="uniq_attempt_assessment_response"),
        ]
