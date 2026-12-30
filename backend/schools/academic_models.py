from django.conf import settings
from django.db import models
from django.db.models import Q


class SchoolScopedModel(models.Model):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class AcademicYear(SchoolScopedModel):
    name = models.CharField(max_length=40)
    start_date = models.DateField()
    end_date = models.DateField()
    is_current = models.BooleanField(default=False)

    class Meta:
        ordering = ["-start_date"]
        constraints = [
            models.UniqueConstraint(fields=["school", "name"], name="uniq_academic_year_school_name"),
            models.UniqueConstraint(fields=["school"], condition=Q(is_current=True), name="uniq_current_year_per_school"),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.end_date <= self.start_date:
            raise ValidationError({"end_date": "End date must be after start date."})


class Term(SchoolScopedModel):
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.CASCADE, related_name="terms")
    name = models.CharField(max_length=60)
    sequence = models.PositiveSmallIntegerField()
    start_date = models.DateField()
    end_date = models.DateField()

    class Meta:
        ordering = ["academic_year", "sequence"]
        constraints = [
            models.UniqueConstraint(fields=["academic_year", "sequence"], name="uniq_term_sequence_year"),
            models.UniqueConstraint(fields=["academic_year", "name"], name="uniq_term_name_year"),
        ]


class Curriculum(SchoolScopedModel):
    class Pathway(models.TextChoices):
        ZIMSEC = "zimsec", "ZIMSEC"
        CAMBRIDGE = "cambridge", "Cambridge"
        OTHER = "other", "Other"

    name = models.CharField(max_length=120)
    code = models.SlugField(max_length=60)
    pathway = models.CharField(max_length=20, choices=Pathway.choices, default=Pathway.ZIMSEC)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["school", "code"], name="uniq_curriculum_code_school")]


class EducationLevel(SchoolScopedModel):
    curriculum = models.ForeignKey(Curriculum, on_delete=models.CASCADE, related_name="levels")
    name = models.CharField(max_length=100)
    sequence = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["sequence", "name"]
        constraints = [models.UniqueConstraint(fields=["curriculum", "name"], name="uniq_level_name_curriculum")]


class Grade(SchoolScopedModel):
    level = models.ForeignKey(EducationLevel, on_delete=models.CASCADE, related_name="grades")
    name = models.CharField(max_length=80)
    sequence = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["sequence", "name"]
        constraints = [models.UniqueConstraint(fields=["level", "name"], name="uniq_grade_name_level")]


class Subject(SchoolScopedModel):
    curriculum = models.ForeignKey(Curriculum, on_delete=models.CASCADE, related_name="subjects")
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=30, blank=True)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["curriculum", "name"], name="uniq_subject_name_curriculum")]


class Topic(SchoolScopedModel):
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name="topics")
    name = models.CharField(max_length=180)
    sequence = models.PositiveSmallIntegerField(default=1)
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["sequence", "name"]
        constraints = [models.UniqueConstraint(fields=["subject", "name"], name="uniq_topic_name_subject")]


class LearningObjective(SchoolScopedModel):
    topic = models.ForeignKey(Topic, on_delete=models.CASCADE, related_name="objectives")
    code = models.CharField(max_length=40, blank=True)
    description = models.TextField()
    sequence = models.PositiveSmallIntegerField(default=1)

    class Meta:
        ordering = ["sequence", "id"]


class ClassGroup(SchoolScopedModel):
    academic_year = models.ForeignKey(AcademicYear, on_delete=models.PROTECT, related_name="classes")
    grade = models.ForeignKey(Grade, on_delete=models.PROTECT, related_name="classes")
    name = models.CharField(max_length=100)
    class_teacher = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="lead_classes")
    capacity = models.PositiveSmallIntegerField(default=40)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["grade", "name"]
        constraints = [models.UniqueConstraint(fields=["academic_year", "name"], name="uniq_class_name_year")]


class Enrollment(SchoolScopedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        WITHDRAWN = "withdrawn", "Withdrawn"

    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="academic_enrollments")
    class_group = models.ForeignKey(ClassGroup, on_delete=models.PROTECT, related_name="enrollments")
    enrolled_on = models.DateField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "class_group"], name="uniq_student_class_enrollment")]
        indexes = [models.Index(fields=["school", "class_group", "status"], name="enrol_school_class_status")]


class TeacherAllocation(SchoolScopedModel):
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="teaching_allocations")
    class_group = models.ForeignKey(ClassGroup, on_delete=models.CASCADE, related_name="teacher_allocations")
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT, related_name="teacher_allocations")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["teacher", "class_group", "subject"], name="uniq_teacher_class_subject")]


class ParentStudentLink(SchoolScopedModel):
    parent = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="linked_learners")
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="linked_guardians")
    relationship = models.CharField(max_length=40, blank=True)
    is_primary_contact = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["parent", "student"], name="uniq_parent_student_link")]
