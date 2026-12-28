from rest_framework import permissions, viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from accounts.permissions import IsApprovedSchoolMember
from . import academic_models as academic
from . import academic_serializers as serializers


class IsSchoolAcademicManager(permissions.BasePermission):
    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or not user.is_active or getattr(user, "must_change_password", False):
            return False
        if user.is_superuser or user.role == "super_admin":
            return request.method in permissions.SAFE_METHODS
        return user.role == "school_admin" and bool(user.school_id and user.school.status == "approved")


class SchoolAcademicViewSet(viewsets.ModelViewSet):
    permission_classes = [IsSchoolAcademicManager]
    model = None
    serializer_class = None

    def get_queryset(self):
        queryset = self.model.objects.all()
        user = self.request.user
        if user.is_superuser or user.role == "super_admin":
            school_id = self.request.query_params.get("school")
            if not school_id:
                return queryset.none()
            return queryset.filter(school_id=school_id)
        return queryset.filter(school_id=user.school_id)

    def perform_create(self, serializer):
        if not self.request.user.school_id:
            raise PermissionDenied("A school administrator account is required to create academic records.")
        serializer.save(school=self.request.user.school)

    def perform_update(self, serializer):
        if not self.request.user.school_id:
            raise PermissionDenied("Platform administrators have read-only access to this endpoint.")
        serializer.save(school=self.request.user.school)


def viewset(model, serializer):
    return type(f"{model.__name__}ViewSet", (SchoolAcademicViewSet,), {"model": model, "serializer_class": serializer})


AcademicYearViewSet = viewset(academic.AcademicYear, serializers.AcademicYearSerializer)
TermViewSet = viewset(academic.Term, serializers.TermSerializer)
CurriculumViewSet = viewset(academic.Curriculum, serializers.CurriculumSerializer)
EducationLevelViewSet = viewset(academic.EducationLevel, serializers.EducationLevelSerializer)
GradeViewSet = viewset(academic.Grade, serializers.GradeSerializer)
SubjectViewSet = viewset(academic.Subject, serializers.SubjectSerializer)
TopicViewSet = viewset(academic.Topic, serializers.TopicSerializer)
LearningObjectiveViewSet = viewset(academic.LearningObjective, serializers.LearningObjectiveSerializer)
ClassGroupViewSet = viewset(academic.ClassGroup, serializers.ClassGroupSerializer)
EnrollmentViewSet = viewset(academic.Enrollment, serializers.EnrollmentSerializer)
TeacherAllocationViewSet = viewset(academic.TeacherAllocation, serializers.TeacherAllocationSerializer)
ParentStudentLinkViewSet = viewset(academic.ParentStudentLink, serializers.ParentStudentLinkSerializer)


from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .academic_models import Enrollment


class TeacherOverviewView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        if request.user.role != "teacher":
            return Response({"detail": "Teacher access is required."}, status=status.HTTP_403_FORBIDDEN)
        allocations = (
            academic.TeacherAllocation.objects
            .filter(school_id=request.user.school_id, teacher=request.user)
            .select_related("class_group", "class_group__grade", "class_group__grade__level",
                            "class_group__academic_year", "subject")
            .order_by("class_group__grade__sequence", "class_group__name", "subject__name")
        )
        items = []
        for allocation in allocations:
            group = allocation.class_group
            items.append({
                "id": allocation.id,
                "subject": allocation.subject.name,
                "subject_code": allocation.subject.code,
                "class_name": group.name,
                "grade": group.grade.name,
                "education_level": group.grade.level.name,
                "academic_year": group.academic_year.name,
                "active_students": Enrollment.objects.filter(
                    school_id=request.user.school_id,
                    class_group=group,
                    status=Enrollment.Status.ACTIVE,
                ).count(),
            })
        return Response({"assignments": items, "assignment_count": len(items)})
