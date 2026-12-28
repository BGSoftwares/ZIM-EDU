from datetime import date

from django.db import IntegrityError, transaction
from django.utils.dateparse import parse_date
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.audit import record_audit_event
from accounts.permissions import IsApprovedSchoolMember
from .academic_models import ClassGroup, Enrollment, Grade
from .phase24_models import LearnerProgressionDecision


class LearnerProgressionView(APIView):
    """School-admin graduation and repeat-year decisions with preserved enrolment history."""
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        if request.user.role != "school_admin":
            return Response({"detail": "Only a school administrator can review progression decisions."}, status=403)
        class_id = request.query_params.get("class_group")
        if not class_id:
            return Response({"detail": "class_group is required."}, status=400)
        try:
            group = ClassGroup.objects.get(pk=int(class_id), school_id=request.user.school_id, is_active=True)
        except (TypeError, ValueError, ClassGroup.DoesNotExist):
            return Response({"detail": "Class not found in your school."}, status=404)
        learners = Enrollment.objects.filter(
            school_id=request.user.school_id, class_group=group, status=Enrollment.Status.ACTIVE
        ).select_related("student").order_by("student__last_name", "student__first_name", "student__username")
        grades = Grade.objects.filter(
            school_id=request.user.school_id, level__curriculum_id=group.grade.level.curriculum_id
        ).select_related("level")
        highest_rank = max(((grade.level.sequence, grade.sequence) for grade in grades), default=None)
        is_final_grade = highest_rank == (group.grade.level.sequence, group.grade.sequence)
        return Response({
            "class_group": {"id": group.id, "name": group.name, "grade": group.grade.name,
                            "academic_year": group.academic_year.name, "is_final_grade": is_final_grade},
            "learners": [{
                "enrollment_id": item.id, "student_id": item.student_id,
                "name": item.student.get_full_name() or item.student.username,
                "username": item.student.username,
            } for item in learners],
        })

    def post(self, request):
        user = request.user
        if user.role != "school_admin" or not user.school_id:
            return Response({"detail": "Only a school administrator can record progression decisions."}, status=403)
        data = request.data
        decision = str(data.get("decision", "")).strip().lower()
        raw_ids = data.get("learner_ids")
        try:
            source_id = int(data.get("source_class"))
            effective_on = parse_date(str(data.get("effective_on", date.today().isoformat())))
            target_id = int(data.get("target_class")) if data.get("target_class") not in (None, "") else None
            if decision not in {LearnerProgressionDecision.Decision.GRADUATE, LearnerProgressionDecision.Decision.REPEAT}:
                raise ValueError
            if not isinstance(raw_ids, list) or not raw_ids or len(raw_ids) > 500:
                raise ValueError
            learner_ids = [int(value) for value in raw_ids]
            if len(set(learner_ids)) != len(learner_ids) or effective_on is None:
                raise ValueError
            reason = str(data.get("reason", "")).strip()
            if len(reason) > 500:
                raise ValueError
        except (TypeError, ValueError):
            return Response({"detail": "Provide a valid decision, source class, effective date and a unique learner ID list (maximum 500)."}, status=400)

        try:
            with transaction.atomic():
                source = ClassGroup.objects.select_for_update().select_related(
                    "academic_year", "grade", "grade__level"
                ).get(pk=source_id, school_id=user.school_id, is_active=True)
                target = None
                if decision == LearnerProgressionDecision.Decision.GRADUATE:
                    if target_id is not None:
                        return Response({"detail": "Graduation does not use a target class."}, status=400)
                    grades = Grade.objects.filter(
                        school_id=user.school_id, level__curriculum_id=source.grade.level.curriculum_id
                    ).select_related("level")
                    highest_rank = max(((grade.level.sequence, grade.sequence) for grade in grades), default=None)
                    if highest_rank != (source.grade.level.sequence, source.grade.sequence):
                        return Response({"detail": "Graduation is only available from the highest configured grade in this curriculum."}, status=400)
                    if effective_on < source.academic_year.start_date or effective_on > source.academic_year.end_date:
                        return Response({"detail": "Graduation date must fall within the source academic year."}, status=400)
                else:
                    if target_id is None:
                        return Response({"detail": "Select a target class for repeat-year decisions."}, status=400)
                    target = ClassGroup.objects.select_for_update().select_related("academic_year", "grade").get(
                        pk=target_id, school_id=user.school_id, is_active=True
                    )
                    if target.grade_id != source.grade_id or target.academic_year.start_date <= source.academic_year.start_date:
                        return Response({"detail": "Repeat-year target must use the same grade in a later academic year."}, status=400)
                    if effective_on < target.academic_year.start_date or effective_on > target.academic_year.end_date:
                        return Response({"detail": "Repeat-year effective date must fall within the target academic year."}, status=400)

                if LearnerProgressionDecision.objects.filter(
                    school_id=user.school_id,
                    source_enrollment__class_group=source,
                    source_enrollment__student_id__in=learner_ids,
                ).exists():
                    return Response({"detail": "A progression decision already exists for at least one selected learner."}, status=409)

                current = list(Enrollment.objects.select_for_update().filter(
                    school_id=user.school_id, class_group=source, student_id__in=learner_ids,
                    status=Enrollment.Status.ACTIVE, student__role="student", student__school_id=user.school_id,
                ).select_related("student"))
                if len(current) != len(learner_ids):
                    return Response({"detail": "Every selected learner must have an active enrolment in the source class at this school."}, status=400)
                if target and Enrollment.objects.filter(
                    school_id=user.school_id, class_group=target, student_id__in=learner_ids
                ).exists():
                    return Response({"detail": "At least one selected learner already has an enrolment in the target class."}, status=409)
                if target:
                    occupied = Enrollment.objects.filter(school_id=user.school_id, class_group=target, status=Enrollment.Status.ACTIVE).count()
                    if occupied + len(current) > target.capacity:
                        return Response({"detail": "The repeat-year target class does not have enough capacity."}, status=409)

                for enrollment in current:
                    LearnerProgressionDecision.objects.create(
                        school_id=user.school_id, source_enrollment=enrollment, target_class=target,
                        decision=decision, effective_on=effective_on, reason=reason, decided_by=user,
                    )
                    enrollment.status = Enrollment.Status.COMPLETED
                    enrollment.save(update_fields=["status", "updated_at"])
                    if target:
                        Enrollment.objects.create(
                            school_id=user.school_id, student=enrollment.student, class_group=target,
                            enrolled_on=effective_on, status=Enrollment.Status.ACTIVE,
                        )
                record_audit_event(
                    action="academic.learners_graduated" if decision == LearnerProgressionDecision.Decision.GRADUATE else "academic.learners_repeating_year",
                    actor=user, school=user.school, target=target or source,
                    metadata={"source_class_id": source.id, "target_class_id": target.id if target else None,
                              "learner_ids": learner_ids, "count": len(learner_ids),
                              "effective_on": effective_on.isoformat(), "reason": reason},
                    request=request,
                )
        except ClassGroup.DoesNotExist:
            return Response({"detail": "Source or target class was not found in your school."}, status=404)
        except IntegrityError:
            return Response({"detail": "A progression decision conflicts with an existing record. No changes were saved."}, status=409)

        return Response({
            "detail": f"{len(current)} learner(s) {'graduated' if decision == 'graduate' else 'recorded to repeat the year'} successfully.",
            "decision": decision, "count": len(current), "source_class_id": source.id,
            "target_class_id": target.id if target else None, "effective_on": effective_on.isoformat(),
        })
