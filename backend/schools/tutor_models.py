from django.conf import settings
from django.db import models


class TutorConversation(models.Model):
    class Mode(models.TextChoices):
        TUTOR = "tutor", "Learning tutor"
        PRACTICE = "practice", "Practice questions"

    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="tutor_conversations")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tutor_conversations")
    subject = models.ForeignKey("schools.Subject", null=True, blank=True, on_delete=models.SET_NULL, related_name="tutor_conversations")
    mode = models.CharField(max_length=12, choices=Mode.choices, default=Mode.TUTOR)
    title = models.CharField(max_length=180, default="New learning conversation")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["school", "owner", "updated_at"], name="tutor_convo_owner_updated"),
        ]


class TutorKnowledgeChunk(models.Model):
    school = models.ForeignKey("schools.School", on_delete=models.CASCADE, related_name="tutor_knowledge_chunks")
    resource = models.ForeignKey("schools.LearningResource", on_delete=models.CASCADE, related_name="tutor_chunks")
    sequence = models.PositiveIntegerField()
    page_label = models.CharField(max_length=40, blank=True)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["resource_id", "sequence"]
        constraints = [
            models.UniqueConstraint(fields=["resource", "sequence"], name="uniq_tutor_chunk_resource_sequence"),
        ]
        indexes = [
            models.Index(fields=["school", "resource"], name="tutor_chunk_school_resource"),
        ]


class TutorMessage(models.Model):
    class Role(models.TextChoices):
        USER = "user", "Learner"
        ASSISTANT = "assistant", "AI tutor"

    conversation = models.ForeignKey(TutorConversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=12, choices=Role.choices)
    content = models.TextField()
    provider_model = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["conversation", "created_at"], name="tutor_msg_convo_created")]


class TutorMessageSource(models.Model):
    message = models.ForeignKey(TutorMessage, on_delete=models.CASCADE, related_name="source_links")
    chunk = models.ForeignKey(TutorKnowledgeChunk, null=True, blank=True, on_delete=models.SET_NULL, related_name="message_links")
    excerpt = models.CharField(max_length=700)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["message", "chunk"], name="uniq_tutor_message_chunk"),
        ]
