import mimetypes
from pathlib import Path
from django.db.models import Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.models import AuditEvent
from accounts.permissions import IsApprovedSchoolMember
from .models import LearningResource
from .academic_models import Enrollment, TeacherAllocation, ParentStudentLink, Subject, Grade, ClassGroup, AcademicYear


MAX_RESOURCE_BYTES = 50 * 1024 * 1024
ALLOWED_RESOURCE_TYPES = {
    ".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx",
    ".jpg", ".jpeg", ".png", ".mp4",
}


def resource_manager(user):
    return bool(
        user.is_superuser or user.role in {"super_admin", "school_admin", "content_manager"}
    )


def resource_payload(item):
    return {
        "id": item.id,
        "title": item.title,
        "description": item.description,
        "category": item.category,
        "category_label": item.get_category_display(),
        "subject": item.subject.name if item.subject_id else None,
        "grade": item.grade.name if item.grade_id else None,
        "class_name": item.class_group.name if item.class_group_id else None,
        "academic_year": item.academic_year.name if item.academic_year_id else None,
        "original_filename": item.original_filename,
        "file_size": item.file_size,
        "content_type": item.content_type,
        "status": item.status,
        "review_note": item.review_note,
        "download_count": item.download_count,
        "uploaded_by": item.uploaded_by.get_full_name() or item.uploaded_by.username,
        "created_at": item.created_at,
    }


def visible_resources(user, queryset):
    if resource_manager(user):
        return queryset
    queryset = queryset.filter(status=LearningResource.Status.PUBLISHED)
    if user.role == "student":
        return queryset.filter(
            Q(class_group__isnull=True, grade__isnull=True) |
            Q(class_group__enrollments__student=user, class_group__enrollments__status=Enrollment.Status.ACTIVE) |
            Q(class_group__isnull=True, grade__classes__enrollments__student=user,
              grade__classes__enrollments__status=Enrollment.Status.ACTIVE)
        ).distinct()
    if user.role == "teacher":
        return queryset.filter(
            Q(class_group__isnull=True, grade__isnull=True) |
            Q(class_group__teacher_allocations__teacher=user) |
            Q(class_group__isnull=True, grade__classes__teacher_allocations__teacher=user)
        ).distinct()
    if user.role == "parent":
        linked_student_ids = ParentStudentLink.objects.filter(
            school_id=user.school_id, parent=user
        ).values_list("student_id", flat=True)
        return queryset.filter(
            Q(class_group__isnull=True, grade__isnull=True) |
            Q(class_group__enrollments__student_id__in=linked_student_ids,
              class_group__enrollments__status=Enrollment.Status.ACTIVE) |
            Q(class_group__isnull=True, grade__classes__enrollments__student_id__in=linked_student_ids,
              grade__classes__enrollments__status=Enrollment.Status.ACTIVE)
        ).distinct()
    return queryset.none()


class LearningResourceListCreateView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        queryset = LearningResource.objects.filter(school_id=request.user.school_id).select_related(
            "subject", "grade", "class_group", "academic_year", "uploaded_by"
        )
        queryset = visible_resources(request.user, queryset)
        search = request.query_params.get("search", "").strip()
        category = request.query_params.get("category", "").strip()
        subject = request.query_params.get("subject", "").strip()
        if search:
            queryset = queryset.filter(Q(title__icontains=search) | Q(description__icontains=search) | Q(original_filename__icontains=search))
        if category:
            queryset = queryset.filter(category=category)
        if subject:
            queryset = queryset.filter(subject_id=subject)
        return Response([resource_payload(item) for item in queryset[:200]])

    def post(self, request):
        user = request.user
        if not resource_manager(user) or not user.school_id or user.role == "super_admin" or user.is_superuser:
            return Response({"detail": "Only a school administrator or content manager can upload resources."}, status=status.HTTP_403_FORBIDDEN)
        uploaded = request.FILES.get("file")
        if not uploaded:
            return Response({"file": "Choose a file to upload."}, status=status.HTTP_400_BAD_REQUEST)
        suffix = Path(uploaded.name).suffix.lower()
        if suffix not in ALLOWED_RESOURCE_TYPES:
            return Response({"file": "Unsupported file type. Upload PDF, Office documents, images or MP4 video."}, status=status.HTTP_400_BAD_REQUEST)
        signature = uploaded.read(16)
        uploaded.seek(0)
        ole = b"\\xd0\\xcf\\x11\\xe0\\xa1\\xb1\\x1a\\xe1"
        signatures = {
            ".pdf": signature.startswith(b"%PDF-"),
            ".jpg": signature.startswith(b"\\xff\\xd8\\xff"),
            ".jpeg": signature.startswith(b"\\xff\\xd8\\xff"),
            ".png": signature.startswith(b"\\x89PNG\\r\\n\\x1a\\n"),
            ".mp4": b"ftyp" in signature[4:12],
            ".doc": signature.startswith(ole),
            ".ppt": signature.startswith(ole),
            ".xls": signature.startswith(ole),
            ".docx": signature.startswith(b"PK\\x03\\x04"),
            ".pptx": signature.startswith(b"PK\\x03\\x04"),
            ".xlsx": signature.startswith(b"PK\\x03\\x04"),
        }
        if not signatures.get(suffix, False):
            return Response({"file": "The file content does not match its extension."}, status=status.HTTP_400_BAD_REQUEST)
        if uploaded.size <= 0 or uploaded.size > MAX_RESOURCE_BYTES:
            return Response({"file": "Files must be between 1 byte and 50 MB."}, status=status.HTTP_400_BAD_REQUEST)
        title = request.data.get("title", "").strip()
        category = request.data.get("category", "")
        if not title:
            return Response({"title": "A title is required."}, status=status.HTTP_400_BAD_REQUEST)
        if category not in LearningResource.Category.values:
            return Response({"category": "Choose a valid resource category."}, status=status.HTTP_400_BAD_REQUEST)
        links = {"subject": Subject, "grade": Grade, "class_group": ClassGroup, "academic_year": AcademicYear}
        related = {}
        for field, model in links.items():
            raw = request.data.get(field)
            if raw in (None, ""):
                related[field] = None
                continue
            try:
                related[field] = model.objects.get(pk=raw, school_id=user.school_id)
            except (model.DoesNotExist, ValueError, TypeError):
                return Response({field: "Select a valid record belonging to your school."}, status=status.HTTP_400_BAD_REQUEST)
        if related["class_group"] and related["grade"] and related["class_group"].grade_id != related["grade"].id:
            return Response({"grade": "The grade must match the selected class."}, status=status.HTTP_400_BAD_REQUEST)
        if related["class_group"] and related["academic_year"] and related["class_group"].academic_year_id != related["academic_year"].id:
            return Response({"academic_year": "The academic year must match the selected class."}, status=status.HTTP_400_BAD_REQUEST)
        item = LearningResource.objects.create(
            school_id=user.school_id, title=title[:200],
            description=request.data.get("description", "")[:5000],
            category=category, file=uploaded, original_filename=Path(uploaded.name.replace("\\", "/")).name[:255],
            file_size=uploaded.size, content_type=uploaded.content_type or mimetypes.guess_type(uploaded.name)[0] or "",
            status=LearningResource.Status.PENDING, uploaded_by=user, **related,
        )
        AuditEvent.objects.create(actor=user, school=user.school, action="resource.uploaded",
            target_type="LearningResource", target_id=str(item.id), metadata={"category": item.category, "file_size": item.file_size})
        return Response(resource_payload(item), status=status.HTTP_201_CREATED)


class LearningResourceReviewView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def post(self, request, resource_id):
        user = request.user
        if not resource_manager(user) or not user.school_id or user.role == "super_admin" or user.is_superuser:
            return Response({"detail": "Content moderation access is required."}, status=status.HTTP_403_FORBIDDEN)
        item = get_object_or_404(LearningResource, pk=resource_id, school_id=user.school_id)
        decision = request.data.get("decision")
        note = str(request.data.get("note", ""))[:500]
        if decision not in {"publish", "reject", "archive"}:
            return Response({"decision": "Choose publish, reject or archive."}, status=status.HTTP_400_BAD_REQUEST)
        item.reviewed_by = user
        item.reviewed_at = timezone.now()
        item.review_note = note
        item.status = {
            "publish": LearningResource.Status.PUBLISHED,
            "reject": LearningResource.Status.REJECTED,
            "archive": LearningResource.Status.ARCHIVED,
        }[decision]
        item.save(update_fields=["reviewed_by", "reviewed_at", "review_note", "status", "updated_at"])
        action = {"publish": "resource.published", "reject": "resource.rejected", "archive": "resource.archived"}[decision]
        AuditEvent.objects.create(actor=user, school=user.school, action=action,
            target_type="LearningResource", target_id=str(item.id), metadata={"note": note})
        return Response(resource_payload(item))


class LearningResourceDownloadView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request, resource_id):
        item = get_object_or_404(
            LearningResource.objects.select_related("uploaded_by"),
            pk=resource_id, school_id=request.user.school_id,
        )
        queryset = visible_resources(request.user, LearningResource.objects.filter(pk=item.pk, school_id=request.user.school_id))
        if not queryset.exists():
            return Response({"detail": "This resource is not available to your account."}, status=status.HTTP_404_NOT_FOUND)
        try:
            stream = item.file.open("rb")
        except (FileNotFoundError, OSError, ValueError):
            return Response({"detail": "The stored file is currently unavailable."}, status=status.HTTP_404_NOT_FOUND)
        LearningResource.objects.filter(pk=item.pk).update(download_count=item.download_count + 1)
        AuditEvent.objects.create(actor=request.user, school=request.user.school, action="resource.downloaded",
            target_type="LearningResource", target_id=str(item.id))
        response = FileResponse(stream, as_attachment=True, filename=Path(item.original_filename).name)
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, no-store"
        return response
