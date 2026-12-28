import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("schools", "0006_merge_assessment_migrations"),
    ]

    operations = [
        migrations.AddField(
            model_name="learningresource",
            name="tutor_index_status",
            field=models.CharField(db_index=True, default="not_indexed", max_length=16),
        ),
        migrations.AddField(
            model_name="learningresource",
            name="tutor_index_error",
            field=models.CharField(blank=True, max_length=240),
        ),
        migrations.AddField(
            model_name="learningresource",
            name="tutor_indexed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.CreateModel(
            name="TutorConversation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("mode", models.CharField(choices=[("tutor", "Learning tutor"), ("practice", "Practice questions")], default="tutor", max_length=12)),
                ("title", models.CharField(default="New learning conversation", max_length=180)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("is_archived", models.BooleanField(default=False)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="tutor_conversations", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="tutor_conversations", to="schools.school")),
                ("subject", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="tutor_conversations", to="schools.subject")),
            ],
            options={"ordering": ["-updated_at"]},
        ),
        migrations.CreateModel(
            name="TutorKnowledgeChunk",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("sequence", models.PositiveIntegerField()),
                ("page_label", models.CharField(blank=True, max_length=40)),
                ("content", models.TextField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("resource", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="tutor_chunks", to="schools.learningresource")),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="tutor_knowledge_chunks", to="schools.school")),
            ],
            options={"ordering": ["resource_id", "sequence"]},
        ),
        migrations.CreateModel(
            name="TutorMessage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("role", models.CharField(choices=[("user", "Learner"), ("assistant", "AI tutor")], max_length=12)),
                ("content", models.TextField()),
                ("provider_model", models.CharField(blank=True, max_length=120)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("conversation", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="messages", to="schools.tutorconversation")),
            ],
            options={"ordering": ["created_at", "id"]},
        ),
        migrations.CreateModel(
            name="TutorMessageSource",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("excerpt", models.CharField(max_length=700)),
                ("chunk", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="message_links", to="schools.tutorknowledgechunk")),
                ("message", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="source_links", to="schools.tutormessage")),
            ],
        ),
        migrations.AddIndex(
            model_name="tutorconversation",
            index=models.Index(fields=["school", "owner", "updated_at"], name="tutor_convo_owner_updated"),
        ),
        migrations.AddConstraint(
            model_name="tutorknowledgechunk",
            constraint=models.UniqueConstraint(fields=("resource", "sequence"), name="uniq_tutor_chunk_resource_sequence"),
        ),
        migrations.AddIndex(
            model_name="tutorknowledgechunk",
            index=models.Index(fields=["school", "resource"], name="tutor_chunk_school_resource"),
        ),
        migrations.AddIndex(
            model_name="tutormessage",
            index=models.Index(fields=["conversation", "created_at"], name="tutor_msg_convo_created"),
        ),
        migrations.AddConstraint(
            model_name="tutormessagesource",
            constraint=models.UniqueConstraint(fields=("message", "chunk"), name="uniq_tutor_message_chunk"),
        ),
    ]
