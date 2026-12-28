from datetime import date

from django.db import IntegrityError, transaction
from django.utils.dateparse import parse_date
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.audit import record_audit_event
from accounts.permissions import IsApprovedSchoolMember
from .academic_models import ClassGroup, Enrollment


class LearnerTransitionView(APIView):
    """School-admin workflow for controlled learner transfers and promotion batches."""
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        if request.user.role != "school_admin":
            return Response({"detail": "Only a school administrator can load transition rosters."}, status=403)
        class_id = request.query_params.get("class_group")
        if not class_id:
            return Response({"detail": "class_group is required."}, status=400)
        try:
            group = ClassGroup.objects.get(pk=int(class_id), school_id=request.user.school_id, is_active=True)
        except (ValueError, TypeError, ClassGroup.DoesNotExist):
            return Response({"detail": "Class not found in your school."}, status=404)
        enrollments = Enrollment.objects.filter(
            school_id=request.user.school_id, class_group=group, status=Enrollment.Status.ACTIVE
        ).select_related("student").order_by("student__last_name", "student__first_name", "student__username")
        return Response({
            "class_group": {"id": group.id, "name": group.name, "academic_year_id": group.academic_year_id,
                            "academic_year": group.academic_year.name, "grade": group.grade.name,
                            "active_count": enrollments.count()},
            "learners": [{
                "enrollment_id": item.id, "student_id": item.student_id,
                "name": item.student.get_full_name() or item.student.username,
                "username": item.student.username,
            } for item in enrollments],
        })

    def post(self, request):
        user = request.user
        if user.role != "school_admin" or not user.school_id:
            return Response({"detail": "Only a school administrator can promote or transfer learners."}, status=403)
        data = request.data
        action = str(data.get("action", "")).strip().lower()
        raw_ids = data.get("learner_ids")
        try:
            source_id = int(data.get("source_class"))
            target_id = int(data.get("target_class"))
            effective_on = parse_date(str(data.get("effective_on", date.today().isoformat())))
            if action not in {"promote", "transfer"} or not isinstance(raw_ids, list) or not raw_ids or len(raw_ids) > 500:
                raise ValueError
            learner_ids = [int(value) for value in raw_ids]
            if len(set(learner_ids)) != len(learner_ids) or effective_on is None:
                raise ValueError
        except (TypeError, ValueError):
            return Response({"detail": "Provide an action, source class, target class, effective date and a unique list of learner IDs (maximum 500)."}, status=400)

        school_id = user.school_id
        try:
            with transaction.atomic():
                source = ClassGroup.objects.select_for_update().select_related(
                    "academic_year", "grade", "grade__level"
                ).get(pk=source_id, school_id=school_id, is_active=True)
                target = ClassGroup.objects.select_for_update().select_related(
                    "academic_year", "grade", "grade__level"
                ).get(pk=target_id, school_id=school_id, is_active=True)
                if source.pk == target.pk:
                    return Response({"detail": "Source and target classes must be different."}, status=400)
                if action == "transfer" and source.academic_year_id != target.academic_year_id:
                    return Response({"detail": "A transfer must remain within the same academic year. Use promotion for a new academic year."}, status=400)
                if action == "promote":
                    source_rank = (source.grade.level.sequence * 1000) + source.grade.sequence
                    target_rank = (target.grade.level.sequence * 1000) + target.grade.sequence
                    if target.academic_year.start_date <= source.academic_year.start_date or target_rank <= source_rank:
                        return Response({"detail": "Promotion requires a later academic year and a higher grade or education level."}, status=400)
                if effective_on < target.academic_year.start_date or effective_on > target.academic_year.end_date:
                    return Response({"detail": "The effective date must fall within the target academic year."}, status=400)

                current = list(Enrollment.objects.select_for_update().filter(
                    school_id=school_id, class_group=source, student_id__in=learner_ids,
                    status=Enrollment.Status.ACTIVE, student__role="student", student__school_id=school_id,
                ).select_related("student"))
                if len(current) != len(learner_ids):
                    return Response({"detail": "Every selected learner must have an active enrolment in the source class at this school."}, status=400)
                already_target = Enrollment.objects.filter(
                    school_id=school_id, class_group=target, student_id__in=learner_ids
                ).exists()
                if already_target:
                    return Response({"detail": "At least one selected learner already has an enrolment in the target class."}, status=409)
                occupied = Enrollment.objects.filter(
                    school_id=school_id, class_group=target, status=Enrollment.Status.ACTIVE
                ).count()
                if occupied + len(current) > target.capacity:
                    return Response({"detail": "The target class does not have enough available capacity for this batch."}, status=409)

                previous_status = Enrollment.Status.COMPLETED if action == "promote" else Enrollment.Status.WITHDRAWN
                for enrollment in current:
                    enrollment.status = previous_status
                    enrollment.save(update_fields=["status", "updated_at"])
                    Enrollment.objects.create(
                        school_id=school_id, student=enrollment.student, class_group=target,
                        enrolled_on=effective_on, status=Enrollment.Status.ACTIVE,
                    )
                record_audit_event(
                    action="academic.learners_promoted" if action == "promote" else "academic.learners_transferred",
                    actor=user, school=user.school, target=target,
                    metadata={
                        "source_class_id": source.id, "target_class_id": target.id,
                        "learner_ids": learner_ids, "count": len(learner_ids),
                        "effective_on": effective_on.isoformat(),
                    }, request=request,
                )
        except ClassGroup.DoesNotExist:
            return Response({"detail": "Source or target class was not found in your school."}, status=404)
        except IntegrityError:
            return Response({"detail": "The transition conflicts with an existing learner enrolment. No changes were saved."}, status=409)

        return Response({
            "detail": f"{len(current)} learner(s) {'promoted' if action == 'promote' else 'transferred'} successfully.",
            "action": action, "count": len(current), "source_class_id": source.id,
            "target_class_id": target.id, "effective_on": effective_on.isoformat(),
        }, status=200)
