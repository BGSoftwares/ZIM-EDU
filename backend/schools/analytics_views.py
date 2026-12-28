from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP

from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsApprovedSchoolMember
from .academic_models import ParentStudentLink, TeacherAllocation
from .assessment_models import AssessmentAttempt


PASS_PERCENTAGE = Decimal("50.00")


def _total_marks(attempt):
    return sum((item.marks for item in attempt.assessment.items.all()), 0)


def _percentage(attempt):
    total = _total_marks(attempt)
    if not total or attempt.score is None:
        return None
    return (Decimal(attempt.score) * Decimal("100") / Decimal(total)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def _summary(rows):
    percentages = [row["percentage"] for row in rows if row["percentage"] is not None]
    if not percentages:
        return {
            "attempts": len(rows), "learners": len({row["student_id"] for row in rows}),
            "average_percentage": None, "pass_rate": None, "passes": 0, "needs_support": 0,
        }
    passes = sum(value >= PASS_PERCENTAGE for value in percentages)
    average = (sum(percentages, Decimal("0")) / len(percentages)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    pass_rate = (Decimal(passes) * 100 / Decimal(len(percentages))).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    return {
        "attempts": len(rows), "learners": len({row["student_id"] for row in rows}),
        "average_percentage": str(average), "pass_rate": str(pass_rate),
        "passes": passes, "needs_support": len(percentages) - passes,
    }


class LearningAnalyticsView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        user = request.user
        if not user.school_id:
            return Response({"detail": "A school account is required for analytics."}, status=403)

        qs = AssessmentAttempt.objects.filter(
            school_id=user.school_id, status=AssessmentAttempt.Status.MARKED,
        ).select_related(
            "student", "assessment", "assessment__subject",
            "assessment__class_group", "assessment__academic_year",
        ).prefetch_related("assessment__items")

        if user.role == "student":
            qs = qs.filter(student=user)
        elif user.role == "parent":
            linked = ParentStudentLink.objects.filter(
                school_id=user.school_id, parent=user,
            ).values_list("student_id", flat=True)
            qs = qs.filter(student_id__in=linked)
        elif user.role == "teacher":
            allocations = TeacherAllocation.objects.filter(
                school_id=user.school_id, teacher=user,
            ).values_list("class_group_id", "subject_id")
            allowed = list(allocations)
            if not allowed:
                return Response({"detail": "No teaching allocations are assigned to this account."}, status=403)
            from django.db.models import Q
            allocation_filter = Q()
            for class_id, subject_id in allowed:
                allocation_filter |= Q(
                    assessment__class_group_id=class_id,
                    assessment__subject_id=subject_id,
                )
            qs = qs.filter(allocation_filter)
        elif user.role != "school_admin":
            return Response({"detail": "Analytics access is not available for this role."}, status=403)

        filters = (
            ("academic_year", "assessment__academic_year_id"),
            ("class_group", "assessment__class_group_id"),
            ("subject", "assessment__subject_id"),
        )
        for param, field in filters:
            raw = request.query_params.get(param)
            if raw:
                if not raw.isdigit():
                    return Response({param: "Use a valid numeric identifier."}, status=400)
                qs = qs.filter(**{field: int(raw)})

        rows = []
        for attempt in qs.order_by("-submitted_at", "-started_at"):
            percentage = _percentage(attempt)
            total = attempt.assessment.items.aggregate(value=Sum("marks"))["value"] or 0
            rows.append({
                "attempt_id": attempt.id,
                "student_id": attempt.student_id,
                "student": attempt.student.get_full_name() or attempt.student.username,
                "assessment_id": attempt.assessment_id,
                "assessment": attempt.assessment.title,
                "subject_id": attempt.assessment.subject_id,
                "subject": attempt.assessment.subject.name,
                "class_group_id": attempt.assessment.class_group_id,
                "class_name": attempt.assessment.class_group.name,
                "academic_year_id": attempt.assessment.academic_year_id,
                "academic_year": attempt.assessment.academic_year.name,
                "score": str(attempt.score) if attempt.score is not None else None,
                "total_marks": str(total),
                "percentage": str(percentage) if percentage is not None else None,
                "outcome": "pass" if percentage is not None and percentage >= PASS_PERCENTAGE else "support" if percentage is not None else "pending",
                "submitted_at": attempt.submitted_at,
            })

        def grouped(key):
            buckets = defaultdict(list)
            labels = {}
            for row in rows:
                buckets[row[key]].append(row)
                labels[row[key]] = row
            result = []
            for identity, values in buckets.items():
                sample = labels[identity]
                summary = _summary(values)
                result.append({
                    "id": identity,
                    "name": sample["subject"] if key == "subject_id" else sample["class_name"],
                    **summary,
                })
            return sorted(result, key=lambda item: item["name"].lower())

        learner_buckets = defaultdict(list)
        for row in rows:
            learner_buckets[row["student_id"]].append(row)
        learners = []
        for student_id, values in learner_buckets.items():
            sample = values[0]
            learners.append({"student_id": student_id, "student": sample["student"], **_summary(values)})
        learners.sort(key=lambda item: item["student"].lower())

        summary = _summary(rows)
        return Response({
            "summary": summary,
            "pass_threshold": str(PASS_PERCENTAGE),
            "subjects": grouped("subject_id"),
            "classes": grouped("class_group_id"),
            "learners": learners if user.role in ("teacher", "school_admin") else [],
            "recent_results": rows[:20],
        })
