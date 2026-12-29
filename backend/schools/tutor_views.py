from django.conf import settings
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from accounts.audit import record_audit_event
from accounts.permissions import IsApprovedSchoolMember
from .academic_models import Subject
from .tutor_models import TutorConversation, TutorMessage, TutorMessageSource
from .tutor_services import cited_source_indexes, request_tutor_completion, retrieve_sources


TUTOR_ROLES = {"school_admin", "teacher", "student", "parent"}


def _tutor_access(user):
    return bool(user.school_id and user.role in TUTOR_ROLES and not user.is_superuser)


def _conversation_payload(conversation):
    return {
        "id": conversation.id,
        "title": conversation.title,
        "mode": conversation.mode,
        "subject": conversation.subject_id,
        "subject_name": conversation.subject.name if conversation.subject_id else "",
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
    }


def _message_payload(message, user):
    from .resource_models import LearningResource
    from .resource_views import visible_resources

    sources = []
    resource_ids = message.source_links.filter(
        chunk__school_id=user.school_id
    ).values_list("chunk__resource_id", flat=True)
    allowed_ids = set(visible_resources(
        user,
        LearningResource.objects.filter(pk__in=resource_ids, school_id=user.school_id),
    ).values_list("id", flat=True))
    for link in message.source_links.select_related(
        "chunk", "chunk__resource", "chunk__resource__subject"
    ).all():
        chunk = link.chunk
        if chunk is None:
            continue
        resource = chunk.resource
        if resource.id not in allowed_ids or resource.status != "published":
            continue
        sources.append({
            "title": resource.title,
            "subject": resource.subject.name if resource.subject_id else "",
            "page": chunk.page_label,
            "excerpt": link.excerpt,
        })
    return {
        "id": message.id,
        "role": message.role,
        "content": message.content,
        "created_at": message.created_at,
        "sources": sources,
    }

class TutorConversationListView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        if not _tutor_access(request.user):
            return Response({"detail": "The AI tutor is not available for this account."}, status=403)
        conversations = TutorConversation.objects.filter(
            school_id=request.user.school_id, owner=request.user, is_archived=False,
        ).select_related("subject")[:50]
        return Response([_conversation_payload(item) for item in conversations])

    def post(self, request):
        user = request.user
        if not _tutor_access(user):
            return Response({"detail": "The AI tutor is not available for this account."}, status=403)
        mode = request.data.get("mode", TutorConversation.Mode.TUTOR)
        if mode not in TutorConversation.Mode.values:
            return Response({"mode": "Choose tutor or practice."}, status=400)
        subject = None
        raw_subject = request.data.get("subject")
        if raw_subject not in (None, ""):
            try:
                subject = Subject.objects.get(pk=raw_subject, school_id=user.school_id, is_active=True)
            except (Subject.DoesNotExist, ValueError, TypeError):
                return Response({"subject": "Choose an active subject belonging to your school."}, status=400)
        conversation = TutorConversation.objects.create(
            school_id=user.school_id,
            owner=user,
            subject=subject,
            mode=mode,
            title=("Practice: " if mode == TutorConversation.Mode.PRACTICE else "") + (subject.name if subject else "New learning conversation"),
        )
        record_audit_event(
            actor=user, school=user.school, action="tutor.conversation_created",
            target=conversation,
            metadata={"mode": mode, "subject_id": subject.id if subject else None},
        )
        return Response(_conversation_payload(conversation), status=status.HTTP_201_CREATED)


class TutorConversationDetailView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request, conversation_id):
        if not _tutor_access(request.user):
            return Response({"detail": "The AI tutor is not available for this account."}, status=403)
        conversation = get_object_or_404(
            TutorConversation.objects.select_related("subject"),
            pk=conversation_id, school_id=request.user.school_id, owner=request.user,
            is_archived=False,
        )
        messages = conversation.messages.prefetch_related(
            "source_links__chunk__resource__subject"
        ).all()[:200]
        return Response({
            "conversation": _conversation_payload(conversation),
            "messages": [_message_payload(message, request.user) for message in messages],
        })


class TutorMessageCreateView(APIView):
    permission_classes = [IsApprovedSchoolMember]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "tutor_chat"

    def post(self, request, conversation_id):
        user = request.user
        if not _tutor_access(user):
            return Response({"detail": "The AI tutor is not available for this account."}, status=403)
        conversation = get_object_or_404(
            TutorConversation.objects.select_related("subject"),
            pk=conversation_id, school_id=user.school_id, owner=user, is_archived=False,
        )
        content = request.data.get("content")
        if not isinstance(content, str) or not content.strip():
            return Response({"content": "Enter a question or learning prompt."}, status=400)
        content = content.strip()
        if len(content) > 4000:
            return Response({"content": "Keep each message to 4,000 characters or fewer."}, status=400)

        user_message = TutorMessage.objects.create(
            conversation=conversation, role=TutorMessage.Role.USER, content=content,
        )
        if conversation.title in {"New learning conversation", "Practice: New learning conversation"}:
            conversation.title = content[:170]
        elif conversation.subject_id and conversation.title.startswith("Practice: "):
            conversation.title = f"Practice: {conversation.subject.name}"
        conversation.updated_at = timezone.now()
        conversation.save(update_fields=["title", "updated_at"])

        source_chunks = retrieve_sources(
            user, content, subject_id=conversation.subject_id, limit=5,
        )
        history = list(conversation.messages.order_by("-created_at", "-id")[:10])
        history.reverse()
        provider_messages = [
            {"role": item.role, "content": item.content}
            for item in history
        ]
        try:
            answer = request_tutor_completion(
                provider_messages, source_chunks, conversation.mode,
            )
        except RuntimeError as exc:
            code = status.HTTP_503_SERVICE_UNAVAILABLE if "not configured" in str(exc).lower() else status.HTTP_502_BAD_GATEWAY
            return Response({
                "detail": str(exc),
                "user_message": {"id": user_message.id, "role": "user", "content": user_message.content},
            }, status=code)

        assistant_message = TutorMessage.objects.create(
            conversation=conversation,
            role=TutorMessage.Role.ASSISTANT,
            content=answer,
            provider_model=getattr(settings, "AI_MODEL", "")[:120],
        )
        # A source card is evidence only when the assistant explicitly cites it.
        # This prevents retrieved-but-unused passages being presented as support.
        for source_index in cited_source_indexes(answer, len(source_chunks)):
            chunk = source_chunks[source_index - 1]
            TutorMessageSource.objects.create(
                message=assistant_message,
                chunk=chunk,
                excerpt=chunk.content[:680],
            )
        record_audit_event(
            actor=user, school=user.school, action="tutor.message_created",
            target=conversation,
            metadata={"mode": conversation.mode, "source_count": len(source_chunks)},
        )
        return Response({
            "user_message": _message_payload(user_message, user),
            "assistant_message": _message_payload(assistant_message, user),
        }, status=status.HTTP_201_CREATED)
