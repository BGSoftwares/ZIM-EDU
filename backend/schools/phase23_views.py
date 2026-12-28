import hashlib
import hmac
import json
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.audit import record_audit_event
from accounts.permissions import IsApprovedSchoolMember
from .academic_models import TeacherAllocation
from .assessment_models import Assessment, AssessmentAttempt
from .report_models import ReportCard, ReportCardSubjectResult
from .phase23_models import ReportCardAssessmentWeight, ReportCardTranscriptSignature


def _card_payload(card):
    rows = []
    for result in card.subject_results.select_related("subject").order_by("subject__name"):
        rows.append({
            "subject_id": result.subject_id, "subject": result.subject.name,
            "marks_obtained": str(result.marks_obtained), "maximum_marks": str(result.maximum_marks),
            "teacher_remarks": result.teacher_remarks,
        })
    return {
        "report_card_id": card.id, "school_id": str(card.school_id), "school_name": card.school.name,
        "student_id": card.student_id, "student_name": card.student.get_full_name() or card.student.username,
        "class_group_id": card.class_group_id, "class_name": card.class_group.name,
        "grade_name": card.class_group.grade.name, "academic_year_id": card.academic_year_id,
        "academic_year_name": card.academic_year.name, "term_id": card.term_id, "term_name": card.term.name,
        "status": card.status, "published_at": card.published_at.isoformat() if card.published_at else None,
        "teacher_comment": card.teacher_comment, "headmaster_comment": card.headmaster_comment,
        "subjects": rows,
    }


def _canonical_payload(card):
    return json.dumps(_card_payload(card), sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _signature_for(card):
    payload = _canonical_payload(card)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    signature = hmac.new(settings.SECRET_KEY.encode("utf-8"), digest.encode("ascii"), hashlib.sha256).hexdigest()
    return digest, signature


class AssessmentWeightConfigurationView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        qs = ReportCardAssessmentWeight.objects.filter(school_id=request.user.school_id)
        class_id, term_id, subject_id = (request.query_params.get(key) for key in ("class", "term", "subject"))
        if class_id: qs = qs.filter(class_group_id=class_id)
        if term_id: qs = qs.filter(term_id=term_id)
        if subject_id: qs = qs.filter(subject_id=subject_id)
        return Response([{
            "id": row.id, "class_group_id": row.class_group_id, "term_id": row.term_id,
            "subject_id": row.subject_id, "assessment_type": row.assessment_type,
            "weight_percentage": str(row.weight_percentage),
        } for row in qs.select_related("class_group", "term", "subject")])

    @transaction.atomic
    def post(self, request):
        user = request.user
        if user.role != "school_admin":
            return Response({"detail": "Only school administrators can configure assessment weights."}, status=403)
        try:
            class_id, term_id, subject_id = (int(request.data[key]) for key in ("class_group_id", "term_id", "subject_id"))
            entries = request.data["weights"]
            if not isinstance(entries, list) or not entries:
                raise ValueError
            parsed = []
            for item in entries:
                kind = str(item["assessment_type"])
                weight = Decimal(str(item["weight_percentage"]))
                if kind not in Assessment.Type.values or not weight.is_finite() or weight <= 0 or weight > 100:
                    raise ValueError
                parsed.append((kind, weight))
            if len({kind for kind, _ in parsed}) != len(parsed) or sum((weight for _, weight in parsed), Decimal("0")) != Decimal("100"):
                raise ValueError
        except (KeyError, TypeError, ValueError, InvalidOperation):
            return Response({"detail": "Provide unique assessment types with positive weights totalling exactly 100%."}, status=400)
        from .academic_models import ClassGroup, Term, Subject
        group = ClassGroup.objects.filter(id=class_id, school_id=user.school_id).first()
        term = Term.objects.filter(id=term_id, school_id=user.school_id).first()
        subject = Subject.objects.filter(id=subject_id, school_id=user.school_id, is_active=True).first()
        if not group or not term or not subject or group.academic_year_id != term.academic_year_id:
            return Response({"detail": "Class, term and subject must belong to this school and academic year."}, status=400)
        if not group.grade.level.curriculum_id == subject.curriculum_id:
            return Response({"detail": "Subject does not belong to this class curriculum."}, status=400)
        ReportCardAssessmentWeight.objects.filter(
            school=user.school, class_group=group, term=term, subject=subject
        ).delete()
        rows = [ReportCardAssessmentWeight(
            school=user.school, class_group=group, term=term, subject=subject,
            assessment_type=kind, weight_percentage=weight,
        ) for kind, weight in parsed]
        ReportCardAssessmentWeight.objects.bulk_create(rows)
        record_audit_event(action="report_card.assessment_weights.configured", actor=user, school=user.school, target=group, request=request)
        return Response({"message": "Assessment weights saved.", "weights": [
            {"assessment_type": kind, "weight_percentage": str(weight)} for kind, weight in parsed
        ]}, status=200)


class WeightedAssessmentAggregationView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    @transaction.atomic
    def post(self, request):
        user = request.user
        if user.role not in ("teacher", "school_admin"):
            return Response({"detail": "Teacher or school administrator access is required."}, status=403)
        try:
            card_id, subject_id = int(request.data["report_card_id"]), int(request.data["subject_id"])
        except (KeyError, TypeError, ValueError):
            return Response({"detail": "Choose a valid report card and subject."}, status=400)
        card = ReportCard.objects.select_for_update().filter(id=card_id, school_id=user.school_id).select_related(
            "class_group", "term", "academic_year", "student"
        ).first()
        if not card or card.status != ReportCard.Status.DRAFT:
            return Response({"detail": "Draft report card not found."}, status=404 if not card else 409)
        from .academic_models import Subject
        subject = Subject.objects.filter(id=subject_id, school_id=user.school_id, is_active=True).first()
        if not subject:
            return Response({"detail": "Subject not found in your school."}, status=404)
        if user.role == "teacher" and not TeacherAllocation.objects.filter(
            school_id=user.school_id, teacher=user, class_group=card.class_group, subject=subject
        ).exists():
            return Response({"detail": "You are not allocated to this subject and class."}, status=403)
        weights = list(ReportCardAssessmentWeight.objects.filter(
            school_id=user.school_id, class_group=card.class_group, term=card.term, subject=subject
        ))
        if not weights:
            return Response({"detail": "Configure assessment weights before aggregation."}, status=400)
        weighted_total, applied_weight, breakdown = Decimal("0"), Decimal("0"), []
        for weight in weights:
            attempts = AssessmentAttempt.objects.filter(
                school_id=user.school_id, student=card.student, status=AssessmentAttempt.Status.MARKED,
                assessment__school_id=user.school_id, assessment__class_group=card.class_group,
                assessment__academic_year=card.academic_year, assessment__subject=subject,
                assessment__created_at__date__range=(card.term.start_date, card.term.end_date),
                assessment__assessment_type=weight.assessment_type,
                assessment__status__in=(Assessment.Status.PUBLISHED, Assessment.Status.CLOSED),
            ).select_related("assessment").annotate(
                max_score=Sum("assessment__items__marks")
            )
            percentages = []
            for attempt in attempts:
                maximum = attempt.max_score or 0
                if maximum and attempt.score is not None:
                    percentages.append(attempt.score * Decimal("100") / Decimal(maximum))
            if not percentages:
                continue
            category_average = sum(percentages, Decimal("0")) / Decimal(len(percentages))
            weighted_total += category_average * weight.weight_percentage / Decimal("100")
            applied_weight += weight.weight_percentage
            breakdown.append({
                "assessment_type": weight.assessment_type,
                "weight_percentage": str(weight.weight_percentage),
                "average_percentage": str(category_average.quantize(Decimal("0.01"))),
                "assessments_count": len(percentages),
            })
        if applied_weight <= 0:
            return Response({"detail": "No marked assessment attempts are available for this learner and subject."}, status=400)
        final_percentage = (weighted_total * Decimal("100") / applied_weight).quantize(Decimal("0.01"))
        result, _ = ReportCardSubjectResult.objects.update_or_create(
            report_card=card, subject=subject,
            defaults={"marks_obtained": final_percentage, "maximum_marks": Decimal("100"), "entered_by": user},
        )
        record_audit_event(action="report_card.weighted_assessment_aggregated", actor=user, school=user.school, target=result, request=request)
        return Response({
            "subject": subject.name, "marks_obtained": str(final_percentage), "maximum_marks": "100",
            "applied_weight_percentage": str(applied_weight), "breakdown": breakdown,
        })


class TranscriptSignatureView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    @transaction.atomic
    def post(self, request, report_card_id):
        user = request.user
        if user.role != "school_admin":
            return Response({"detail": "Only school administrators can sign transcripts."}, status=403)
        card = ReportCard.objects.select_for_update().filter(
            id=report_card_id, school_id=user.school_id, status=ReportCard.Status.PUBLISHED
        ).first()
        if not card:
            return Response({"detail": "Published report card not found."}, status=404)
        digest, signature = _signature_for(card)
        existing = ReportCardTranscriptSignature.objects.filter(report_card=card).first()
        if existing:
            if hmac.compare_digest(existing.payload_hash, digest) and hmac.compare_digest(existing.signature, signature):
                return Response({"message": "Transcript is already signed and unchanged.", "signed_at": existing.signed_at})
            return Response({"detail": "A signed transcript already exists and its contents have changed. Contact an authorized records administrator; signatures cannot be overwritten."}, status=409)
        signed = ReportCardTranscriptSignature.objects.create(
            report_card=card, payload_hash=digest, signature=signature, signed_by=user,
        )
        record_audit_event(action="transcript.signed", actor=user, school=user.school, target=card, request=request)
        return Response({"message": "Transcript digitally signed.", "signed_at": signed.signed_at, "algorithm": signed.algorithm}, status=201)

    def get(self, request, report_card_id):
        user = request.user
        card = ReportCard.objects.filter(id=report_card_id, school_id=user.school_id).select_related(
            "student"
        ).first()
        if not card:
            return Response({"detail": "Transcript not found."}, status=404)
        allowed = user.role == "school_admin"
        if user.role == "teacher":
            allowed = TeacherAllocation.objects.filter(school_id=user.school_id, teacher=user, class_group=card.class_group).exists()
        elif user.role == "student":
            allowed = card.student_id == user.id and card.status == ReportCard.Status.PUBLISHED
        elif user.role == "parent":
            from .academic_models import ParentStudentLink
            allowed = card.status == ReportCard.Status.PUBLISHED and ParentStudentLink.objects.filter(
                school_id=user.school_id, parent=user, student=card.student
            ).exists()
        if not allowed:
            return Response({"detail": "Transcript not found or access denied."}, status=404)
        signed = ReportCardTranscriptSignature.objects.filter(report_card=card).first()
        if not signed:
            return Response({"signed": False, "valid": False, "message": "This transcript has not been digitally signed."})
        digest, signature = _signature_for(card)
        valid = hmac.compare_digest(signed.payload_hash, digest) and hmac.compare_digest(signed.signature, signature)
        return Response({
            "signed": True, "valid": valid, "algorithm": signed.algorithm,
            "signed_at": signed.signed_at, "payload_hash": signed.payload_hash,
            "message": "Transcript signature is valid." if valid else "Transcript content has changed since signing.",
        })
