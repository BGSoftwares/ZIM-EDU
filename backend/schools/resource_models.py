import uuid
from pathlib import Path
from django.conf import settings
from django.db import models


def resource_upload_path(instance, filename):
    suffix = Path(filename).suffix.lower()
    return f"school-resources/{instance.school_id}/{uuid.uuid4().hex}{suffix}"


class LearningResource(models.Model):
    class Category(models.TextChoices):
        TEXTBOOK = "textbook", "Textbook"
        NOTES = "notes", "Study notes"
        PAST_PAPER = "past_paper", "Past examination paper"
        MARKING_GUIDE = "marking_guide", "Marking guide"
        VIDEO = "video", "Video lesson"
        FLASHCARD = "flashcard", "Flashcards"
        WORKED_EXAMPLE = "worked_example", "Worked example"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING = "pending", "Pending review"
        PUBLISHED = "published", "Published"
        REJECTED = "rejected", "Rejected"
        ARCHIVED = "archived", "Archived"

    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="learning_resources")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=24, choices=Category.choices)
    subject = models.ForeignKey("schools.Subject", null=True, blank=True, on_delete=models.SET_NULL, related_name="learning_resources")
    grade = models.ForeignKey("schools.Grade", null=True, blank=True, on_delete=models.SET_NULL, related_name="learning_resources")
    class_group = models.ForeignKey("schools.ClassGroup", null=True, blank=True, on_delete=models.SET_NULL, related_name="learning_resources")
    academic_year = models.ForeignKey("schools.AcademicYear", null=True, blank=True, on_delete=models.SET_NULL, related_name="learning_resources")
    file = models.FileField(upload_to=resource_upload_path)
    original_filename = models.CharField(max_length=255)
    file_size = models.PositiveBigIntegerField(default=0)
    content_type = models.CharField(max_length=120, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT, db_index=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="uploaded_learning_resources")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="reviewed_learning_resources")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=500, blank=True)
    download_count = models.PositiveIntegerField(default=0)\n    tutor_index_status = models.CharField(max_length=16, default="not_indexed", db_index=True)\n    tutor_index_error = models.CharField(max_length=240, blank=True)\n    tutor_indexed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["school", "status", "created_at"], name="resource_school_status_created"),
            models.Index(fields=["school", "category"], name="resource_school_category"),
        ]

    def __str__(self):
        return self.title
