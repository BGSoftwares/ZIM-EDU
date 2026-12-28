from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.audit import record_audit_event
from accounts.permissions import IsApprovedSchoolMember
from .academic_models import AcademicYear, ClassGroup, Enrollment, ParentStudentLink, Subject, TeacherAllocation, Term
from .report_models import ReportCard, ReportCardSubjectResult


def _card_payload(card):
    results = list(card.subject_results.select_related("subject").all())
    total_obtained = sum((item.marks_obtained for item in results), Decimal("0"))
    total_maximum = sum((item.maximum_marks for item in results), Decimal("0"))
    percentage = (total_obtained * Decimal("100") / total_maximum) if total_maximum else None
    return {
        "id": card.id, "student_id": card.student_id,
        "student": card.student.get_full_name() or card.student.username,
        "class_group_id": card.class_group_id, "class_name": card.class_group.name,
        "grade": card.class_group.grade.name, "academic_year": card.academic_year.name,
        "term_id": card.term_id, "term": card.term.name, "status": card.status,
        "teacher_comment": card.teacher_comment, "headmaster_comment": card.headmaster_comment,
        "published_at": card.published_at,
        "subjects": [{
            "id": item.id, "subject_id": item.subject_id, "subject": item.subject.name,
            "marks_obtained": str(item.marks_obtained), "maximum_marks": str(item.maximum_marks),
            "percentage": str((item.marks_obtained * Decimal("100") / item.maximum_marks).quantize(Decimal("0.01"))),
            "teacher_remarks": item.teacher_remarks,
        } for item in results],
        "total_obtained": str(total_obtained), "total_maximum": str(total_maximum),
        "average_percentage": str(percentage.quantize(Decimal("0.01"))) if percentage is not None else None,
    }


class ReportCardListView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        user = request.user
        qs = ReportCard.objects.filter(school_id=user.school_id).select_related(
            "student", "class_group__grade", "academic_year", "term"
        ).prefetch_related("subject_results__subject")
        if user.role == "student":
            qs = qs.filter(student=user, status=ReportCard.Status.PUBLISHED)
        elif user.role == "parent":
            linked = ParentStudentLink.objects.filter(
                school_id=user.school_id, parent=user
            ).values_list("student_id", flat=True)
            qs = qs.filter(student_id__in=linked, status=ReportCard.Status.PUBLISHED)
        elif user.role == "teacher":
            allocated = TeacherAllocation.objects.filter(
                school_id=user.school_id, teacher=user
            ).values_list("class_group_id", flat=True)
            qs = qs.filter(class_group_id__in=allocated)
        elif user.role != "school_admin":
            return Response({"detail": "Report card access is not available for this role."}, status=403)
        term_id = request.query_params.get("term")
        if term_id:
            qs = qs.filter(term_id=term_id)
        return Response([_card_payload(card) for card in qs])


class ReportCardGenerateView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    @transaction.atomic
    def post(self, request):
        user = request.user
        if user.role != "school_admin":
            return Response({"detail": "Only school administrators can generate report cards."}, status=403)
        try:
            class_id, term_id = int(request.data.get("class_group_id")), int(request.data.get("term_id"))
        except (TypeError, ValueError):
            return Response({"detail": "Choose a valid class and term."}, status=400)
        group = ClassGroup.objects.filter(id=class_id, school_id=user.school_id, is_active=True).select_related("academic_year").first()
        term = Term.objects.filter(id=term_id, school_id=user.school_id).select_related("academic_year").first()
        if not group or not term or group.academic_year_id != term.academic_year_id:
            return Response({"detail": "The class and term must belong to the same academic year and school."}, status=400)
        enrolments = Enrollment.objects.filter(
            school_id=user.school_id, class_group=group, status=Enrollment.Status.ACTIVE
        ).select_related("student")
        created, existing = 0, 0
        for enrolment in enrolments:
            _, was_created = ReportCard.objects.get_or_create(
                school=user.school, student=enrolment.student, class_group=group,
                academic_year=group.academic_year, term=term,
            )
            created += int(was_created)
            existing += int(not was_created)
        record_audit_event(action="report_cards.generated", actor=user, school=user.school, target=group, request=request)
        return Response({"created": created, "existing": existing, "message": "Draft report cards are ready for review."})


class ReportCardSubjectResultView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    @transaction.atomic
    def post(self, request):
        user = request.user
        if user.role not in ("teacher", "school_admin"):
            return Response({"detail": "Teacher or school administrator access is required."}, status=403)
        try:
            card_id, subject_id = int(request.data.get("report_card_id")), int(request.data.get("subject_id"))
            obtained = Decimal(str(request.data.get("marks_obtained")))
            maximum = Decimal(str(request.data.get("maximum_marks", "100")))
        except (TypeError, ValueError, InvalidOperation):
            return Response({"detail": "Enter valid report card, subject and numeric marks."}, status=400)
        if not obtained.is_finite() or not maximum.is_finite() or maximum <= 0 or obtained < 0 or obtained > maximum:
            return Response({"marks_obtained": "Marks must be between zero and the positive maximum mark."}, status=400)
        card = ReportCard.objects.select_for_update().filter(
            id=card_id, school_id=user.school_id
        ).select_related("class_group").first()
        subject = Subject.objects.filter(id=subject_id, school_id=user.school_id, is_active=True).first()
        if not card or not subject:
            return Response({"detail": "Report card or subject was not found in your school."}, status=404)
        if card.status != ReportCard.Status.DRAFT:
            return Response({"detail": "Published report cards are locked. An administrator must unpublish them before corrections."}, status=409)
        if user.role == "teacher" and not TeacherAllocation.objects.filter(
            school_id=user.school_id, teacher=user, class_group=card.class_group, subject=subject
        ).exists():
            return Response({"detail": "You are not allocated to teach this subject in this class."}, status=403)
        if subject.curriculum_id != card.class_group.grade.level.curriculum_id:
            return Response({"detail": "Subject does not belong to this class curriculum."}, status=400)
        result, _ = ReportCardSubjectResult.objects.update_or_create(
            report_card=card, subject=subject,
            defaults={
                "marks_obtained": obtained, "maximum_marks": maximum,
                "teacher_remarks": str(request.data.get("teacher_remarks", "")).strip()[:500],
                "entered_by": user,
            },
        )
        record_audit_event(action="report_card.subject_result.saved", actor=user, school=user.school, target=result, request=request)
        return Response({"id": result.id, "message": "Subject result saved."})


class ReportCardCommentView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def post(self, request, report_card_id):
        user = request.user
        if user.role != "school_admin":
            return Response({"detail": "Only the school administrator can enter the headmaster comment."}, status=403)
        card = ReportCard.objects.filter(id=report_card_id, school_id=user.school_id).first()
        if not card:
            return Response({"detail": "Report card not found."}, status=404)
        if card.status != ReportCard.Status.DRAFT:
            return Response({"detail": "Published report cards are locked."}, status=409)
        card.headmaster_comment = str(request.data.get("headmaster_comment", "")).strip()[:4000]
        card.teacher_comment = str(request.data.get("teacher_comment", "")).strip()[:4000]
        card.save(update_fields=["headmaster_comment", "teacher_comment", "updated_at"])
        record_audit_event(action="report_card.comments.saved", actor=user, school=user.school, target=card, request=request)
        return Response({"message": "Report card comments saved."})


class ReportCardPublishView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    @transaction.atomic
    def post(self, request, report_card_id):
        user = request.user
        if user.role != "school_admin":
            return Response({"detail": "Only the school administrator can publish report cards."}, status=403)
        card = ReportCard.objects.select_for_update().filter(
            id=report_card_id, school_id=user.school_id
        ).select_related("student", "class_group__grade", "academic_year", "term").first()
        if not card:
            return Response({"detail": "Report card not found."}, status=404)
        if card.status == ReportCard.Status.PUBLISHED:
            return Response({"detail": "This report card has already been published."}, status=409)
        if not card.subject_results.exists():
            return Response({"detail": "Add at least one subject result before publishing."}, status=400)
        card.status = ReportCard.Status.PUBLISHED
        card.published_by = user
        card.published_at = timezone.now()
        card.save(update_fields=["status", "published_by", "published_at", "updated_at"])
        record_audit_event(action="report_card.published", actor=user, school=user.school, target=card, request=request)
        return Response(_card_payload(card))


class ReportCardDetailView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request, report_card_id):
        card = ReportCard.objects.filter(id=report_card_id, school_id=request.user.school_id).select_related(
            "student", "class_group__grade", "academic_year", "term"
        ).prefetch_related("subject_results__subject").first()
        if not card:
            return Response({"detail": "Report card not found."}, status=404)
        user = request.user
        allowed = user.role == "school_admin"
        if user.role == "teacher":
            allowed = TeacherAllocation.objects.filter(
                school_id=user.school_id, teacher=user, class_group=card.class_group
            ).exists()
        elif user.role == "student":
            allowed = card.student_id == user.id and card.status == ReportCard.Status.PUBLISHED
        elif user.role == "parent":
            allowed = card.status == ReportCard.Status.PUBLISHED and ParentStudentLink.objects.filter(
                school_id=user.school_id, parent=user, student=card.student
            ).exists()
        if not allowed:
            return Response({"detail": "Report card not found or access denied."}, status=404)
        return Response(_card_payload(card))
