from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.throttling import ScopedRateThrottle
from accounts.permissions import IsPlatformAdministrator, IsApprovedSchoolMember
from accounts.audit import record_audit_event
from .models import School
from .serializers import SchoolRegistrationSerializer, SchoolSummarySerializer, SchoolMemberSerializer

User = get_user_model()

class SchoolRegistrationView(APIView):
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "school_registration"
    def post(self, request):
        serializer = SchoolRegistrationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        school = serializer.save()
        record_audit_event(action="school.registration_submitted", school=school, target=school, metadata={"status": school.status}, request=request)
        return Response({"detail": "School registration submitted. A platform administrator must approve it before accounts can sign in.", "school": SchoolSummarySerializer(school).data}, status=status.HTTP_201_CREATED)

class PlatformSchoolListView(APIView):
    permission_classes = [IsPlatformAdministrator]
    def get(self, request):
        schools = School.objects.annotate(member_count=Count("members")).order_by("-created_at")
        state = request.query_params.get("status")
        if state in School.Status.values:
            schools = schools.filter(status=state)
        return Response(SchoolSummarySerializer(schools, many=True).data)

class PlatformSchoolApprovalView(APIView):
    permission_classes = [IsPlatformAdministrator]
    @transaction.atomic
    def post(self, request, school_id):
        try:
            school = School.objects.select_for_update().get(pk=school_id)
        except School.DoesNotExist:
            return Response({"detail": "School not found."}, status=status.HTTP_404_NOT_FOUND)
        decision = request.data.get("decision")
        if decision not in ("approve", "suspend", "reject"):
            return Response({"detail": "decision must be approve, suspend or reject."}, status=status.HTTP_400_BAD_REQUEST)
        if decision == "approve":
            school.status = School.Status.APPROVED
            school.approved_at = timezone.now()
            school.approved_by = request.user
            school.save(update_fields=["status", "approved_at", "approved_by", "updated_at"])
            school.members.update(is_active=True)
            record_audit_event(action="school.approved", actor=request.user, school=school, target=school, request=request)
            message = "School approved. Its registered school administrator can now sign in."
        else:
            school.status = School.Status.SUSPENDED if decision == "suspend" else School.Status.REJECTED
            school.save(update_fields=["status", "updated_at"])
            school.members.update(is_active=False)
            record_audit_event(action="school.suspended" if decision == "suspend" else "school.rejected", actor=request.user, school=school, target=school, request=request)
            message = "School suspended." if decision == "suspend" else "School registration rejected."
        return Response({"detail": message, "school": SchoolSummarySerializer(school).data})

class SchoolMembersView(APIView):
    permission_classes = [IsApprovedSchoolMember]
    def get(self, request):
        if request.user.role not in (User.Role.SCHOOL_ADMIN, User.Role.SUPER_ADMIN) and not request.user.is_superuser:
            return Response({"detail": "Only school administrators can manage school members."}, status=status.HTTP_403_FORBIDDEN)
        if request.user.is_superuser or request.user.role == User.Role.SUPER_ADMIN:
            school_id = request.query_params.get("school")
            if not school_id:
                return Response({"detail": "A school query parameter is required for platform administrators."}, status=400)
            members = User.objects.filter(school_id=school_id)
        else:
            members = User.objects.filter(school=request.user.school)
        return Response(SchoolMemberSerializer(members.order_by("role", "last_name"), many=True).data)
    def post(self, request):
        if request.user.role != User.Role.SCHOOL_ADMIN:
            return Response({"detail": "Only a school administrator can add school members."}, status=status.HTTP_403_FORBIDDEN)
        if not request.user.school_id:
            return Response({"detail": "Your account is not linked to a school."}, status=400)
        if request.data.get("role") == User.Role.STUDENT:
            from .entitlements import learner_limit_error
            learner_count = User.objects.filter(
                school_id=request.user.school_id, role=User.Role.STUDENT
            ).count()
            blocked = learner_limit_error(request.user.school_id, learner_count)
            if blocked:
                return blocked
        serializer = SchoolMemberSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        member = serializer.save()
        record_audit_event(action="school.member_created", actor=request.user, school=request.user.school, target=member, metadata={"role": member.role}, request=request)
        return Response(SchoolMemberSerializer(member).data, status=status.HTTP_201_CREATED)
