from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.db.models import Q, Max
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import AuditEvent
from accounts.permissions import IsApprovedSchoolMember
from . import academic_models as academic
from .assessment_models import (
    Question, Assessment, AssessmentQuestion, AssessmentAttempt, AssessmentResponse,
)


def is_school_admin(user):
    return user.role == "school_admin" and bool(user.school_id)


def is_assessment_manager(user):
    return is_school_admin(user) or user.role == "teacher"


def can_manage_assessment(user, assessment):
    if is_school_admin(user):
        return assessment.school_id == user.school_id
    return bool(
        user.role == "teacher"
        and assessment.school_id == user.school_id
        and assessment.created_by_id == user.id
        and academic.TeacherAllocation.objects.filter(
            school_id=user.school_id, teacher=user,
            class_group=assessment.class_group, subject=assessment.subject,
        ).exists()
    )


def can_manage_question(user, question):
    if is_school_admin(user):
        return question.school_id == user.school_id
    return bool(
        user.role == "teacher"
        and question.school_id == user.school_id
        and question.created_by_id == user.id
        and academic.TeacherAllocation.objects.filter(
            school_id=user.school_id, teacher=user, subject=question.subject
        ).exists()
    )


def question_payload(question, include_key=True):
    data = {
        "id": question.id,
        "subject": question.subject.name,
        "subject_id": question.subject_id,
        "topic": question.topic.name if question.topic_id else None,
        "topic_id": question.topic_id,
        "grade": question.grade.name if question.grade_id else None,
        "grade_id": question.grade_id,
        "question_type": question.question_type,
        "difficulty": question.difficulty,
        "prompt": question.prompt,
        "options": question.options,
        "explanation": question.explanation if include_key else "",
        "default_marks": str(question.default_marks),
        "status": question.status,
        "created_by": question.created_by.get_full_name() or question.created_by.username,
        "created_at": question.created_at,
    }
    if include_key:
        data["answer_key"] = question.answer_key
    return data


def assessment_payload(assessment, include_questions=True, include_keys=False):
    items = []
    if include_questions:
        for item in assessment.items.select_related("question", "question__subject", "question__topic").all():
            question = question_payload(item.question, include_key=include_keys)
            items.append({
                "id": item.id,
                "position": item.position,
                "marks": str(item.marks or item.question.default_marks),
                "question": question,
            })
    return {
        "id": assessment.id,
        "title": assessment.title,
        "instructions": assessment.instructions,
        "kind": assessment.kind,
        "subject": assessment.subject.name,
        "subject_id": assessment.subject_id,
        "grade": assessment.grade.name,
        "grade_id": assessment.grade_id,
        "class_name": assessment.class_group.name,
        "class_group_id": assessment.class_group_id,
        "academic_year": assessment.academic_year.name,
        "academic_year_id": assessment.academic_year_id,
        "term_id": assessment.term_id,
        "duration_minutes": assessment.duration_minutes,
        "max_attempts": assessment.max_attempts,
        "opens_at": assessment.opens_at,
        "closes_at": assessment.closes_at,
        "total_marks": str(assessment.total_marks),
        "status": assessment.status,
        "question_count": len(items) if include_questions else assessment.items.count(),
        "items": items,
        "created_by": assessment.created_by.get_full_name() or assessment.created_by.username,
        "created_at": assessment.created_at,
    }


def _school_record(model, value, school_id, field, required=False):
    if value in (None, "") and not required:
        return None, None
    try:
        return model.objects.get(pk=value, school_id=school_id), None
    except (model.DoesNotExist, ValueError, TypeError):
        return None, {field: "Select a valid record belonging to your school."}


class QuestionBankView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        user = request.user
        if not is_assessment_manager(user):
            return Response({"detail": "Teacher or school administrator access is required."}, status=403)
        queryset = Question.objects.filter(school_id=user.school_id).select_related(
            "subject", "topic", "grade", "created_by"
        )
        if user.role == "teacher":
            queryset = queryset.filter(created_by=user)
        for key, field in (("subject", "subject_id"), ("grade", "grade_id"),
                           ("topic", "topic_id"), ("question_type", "question_type"),
                           ("difficulty", "difficulty"), ("status", "status")):
            value = request.query_params.get(key)
            if value:
                queryset = queryset.filter(**{field: value})
        search = request.query_params.get("search", "").strip()
        if search:
            queryset = queryset.filter(Q(prompt__icontains=search) | Q(explanation__icontains=search))
        return Response([question_payload(item) for item in queryset[:250]])

    def post(self, request):
        user = request.user
        if not is_assessment_manager(user):
            return Response({"detail": "Teacher or school administrator access is required."}, status=403)
        subject, error = _school_record(academic.Subject, request.data.get("subject"), user.school_id, "subject", True)
        if error:
            return Response(error, status=400)
        topic, error = _school_record(academic.Topic, request.data.get("topic"), user.school_id, "topic")
        if error:
            return Response(error, status=400)
        grade, error = _school_record(academic.Grade, request.data.get("grade"), user.school_id, "grade")
        if error:
            return Response(error, status=400)
        if topic and topic.subject_id != subject.id:
            return Response({"topic": "Choose a topic belonging to the selected subject."}, status=400)
        if grade and grade.level.curriculum_id != subject.curriculum_id:
            return Response({"grade": "The grade and subject must use the same curriculum."}, status=400)
        if user.role == "teacher" and not academic.TeacherAllocation.objects.filter(
            school_id=user.school_id, teacher=user, subject=subject
        ).exists():
            return Response({"detail": "You may only create questions for subjects allocated to you."}, status=403)
        if user.role == "teacher" and grade and not academic.TeacherAllocation.objects.filter(
            school_id=user.school_id, teacher=user, subject=subject, class_group__grade=grade
        ).exists():
            return Response({"detail": "You may only create questions for grades you teach in this subject."}, status=403)

        qtype = request.data.get("question_type")
        if qtype not in Question.Type.values:
            return Response({"question_type": "Choose a supported question type."}, status=400)
        prompt = request.data.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            return Response({"prompt": "A question prompt is required."}, status=400)
        options = request.data.get("options", [])
        answer_key = request.data.get("answer_key", {})
        if qtype == Question.Type.MULTIPLE_CHOICE:
            if not isinstance(options, list) or len(options) < 2:
                return Response({"options": "Multiple-choice questions need at least two options."}, status=400)
            option_ids = [item.get("id") for item in options if isinstance(item, dict)]
            if len(option_ids) != len(options) or len(set(option_ids)) != len(option_ids) or not all(isinstance(x, str) and x for x in option_ids):
                return Response({"options": "Each option needs a unique text ID and label."}, status=400)
            if not isinstance(answer_key, str) or answer_key not in option_ids:
                return Response({"answer_key": "Select one of the supplied option IDs as the correct answer."}, status=400)
        elif qtype == Question.Type.TRUE_FALSE:
            if not isinstance(answer_key, bool):
                return Response({"answer_key": "True/false questions need a boolean correct answer."}, status=400)
            options = []
        elif qtype == Question.Type.SHORT_ANSWER:
            if not isinstance(answer_key, (str, list)) or not answer_key:
                return Response({"answer_key": "Provide at least one accepted short answer."}, status=400)
            options = []
        else:
            options = options if isinstance(options, list) else []
            answer_key = answer_key if isinstance(answer_key, dict) else {}
        try:
            marks = Decimal(str(request.data.get("default_marks", "1")))
            if marks <= 0 or marks > Decimal("10000"):
                raise InvalidOperation
        except (InvalidOperation, TypeError, ValueError):
            return Response({"default_marks": "Marks must be a positive number up to 10000."}, status=400)
        difficulty = request.data.get("difficulty", Question.Difficulty.STANDARD)
        if difficulty not in Question.Difficulty.values:
            return Response({"difficulty": "Choose a supported difficulty."}, status=400)

        question = Question.objects.create(
            school=user.school, subject=subject, topic=topic, grade=grade, created_by=user,
            question_type=qtype, difficulty=difficulty, prompt=prompt.strip(),
            options=options, answer_key=answer_key,
            explanation=str(request.data.get("explanation", ""))[:5000],
            default_marks=marks, status=Question.Status.ACTIVE,
        )
        AuditEvent.objects.create(actor=user, school=user.school, action="assessment.question_created",
                                  target_type="Question", target_id=str(question.id),
                                  metadata={"subject_id": subject.id, "question_type": qtype})
        return Response(question_payload(question), status=201)


class AssessmentListCreateView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        user = request.user
        if not is_assessment_manager(user):
            return Response({"detail": "Teacher or school administrator access is required."}, status=403)
        queryset = Assessment.objects.filter(school_id=user.school_id).select_related(
            "subject", "grade", "class_group", "academic_year", "created_by"
        )
        if user.role == "teacher":
            queryset = queryset.filter(created_by=user)
        if request.query_params.get("status"):
            queryset = queryset.filter(status=request.query_params["status"])
        return Response([assessment_payload(item, include_questions=False) for item in queryset[:200]])

    def post(self, request):
        user = request.user
        if not is_assessment_manager(user):
            return Response({"detail": "Teacher or school administrator access is required."}, status=403)
        title = request.data.get("title")
        if not isinstance(title, str) or not title.strip():
            return Response({"title": "An assessment title is required."}, status=400)
        fields = {}
        for field, model, required in (
            ("subject", academic.Subject, True), ("grade", academic.Grade, True),
            ("class_group", academic.ClassGroup, True), ("academic_year", academic.AcademicYear, True),
            ("term", academic.Term, False),
        ):
            record, error = _school_record(model, request.data.get(field), user.school_id, field, required)
            if error:
                return Response(error, status=400)
            fields[field] = record
        group = fields["class_group"]
        if group.grade_id != fields["grade"].id or group.academic_year_id != fields["academic_year"].id:
            return Response({"class_group": "The selected class must match the grade and academic year."}, status=400)
        if fields["subject"].curriculum_id != fields["grade"].level.curriculum_id:
            return Response({"subject": "The subject and grade must use the same curriculum."}, status=400)
        if fields["term"] and fields["term"].academic_year_id != fields["academic_year"].id:
            return Response({"term": "The term must belong to the selected academic year."}, status=400)
        if user.role == "teacher" and not academic.TeacherAllocation.objects.filter(
            school_id=user.school_id, teacher=user, class_group=group, subject=fields["subject"]
        ).exists():
            return Response({"detail": "You may only create assessments for your allocated class and subject."}, status=403)

        kind = request.data.get("kind", Assessment.Kind.CLASS_TEST)
        if kind not in Assessment.Kind.values:
            return Response({"kind": "Choose a supported assessment type."}, status=400)
        duration = request.data.get("duration_minutes")
        if duration not in (None, ""):
            try:
                duration = int(duration)
                if not 1 <= duration <= 600:
                    raise ValueError
            except (TypeError, ValueError):
                return Response({"duration_minutes": "Duration must be between 1 and 600 minutes."}, status=400)
        max_attempts = request.data.get("max_attempts", 1)
        try:
            max_attempts = int(max_attempts)
            if not 1 <= max_attempts <= 10:
                raise ValueError
        except (TypeError, ValueError):
            return Response({"max_attempts": "Attempts allowed must be between 1 and 10."}, status=400)
        opens_at = request.data.get("opens_at") or None
        closes_at = request.data.get("closes_at") or None
        if opens_at or closes_at:
            from django.utils.dateparse import parse_datetime
            parsed_open = parse_datetime(opens_at) if opens_at else None
            parsed_close = parse_datetime(closes_at) if closes_at else None
            if (opens_at and (not parsed_open or not timezone.is_aware(parsed_open))) or (closes_at and (not parsed_close or not timezone.is_aware(parsed_close))):
                return Response({"opens_at": "Provide ISO 8601 date-times with a timezone offset."}, status=400)
            if parsed_open and parsed_close and parsed_close <= parsed_open:
                return Response({"closes_at": "Closing time must follow opening time."}, status=400)

        items = request.data.get("items", [])
        if not isinstance(items, list) or len(items) > 100:
            return Response({"items": "Provide up to 100 assessment questions."}, status=400)
        assessment = Assessment.objects.create(
            school=user.school, title=title.strip(), instructions=str(request.data.get("instructions", ""))[:5000],
            kind=kind, duration_minutes=duration, max_attempts=max_attempts,
            opens_at=opens_at, closes_at=closes_at, created_by=user, **fields,
        )
        seen = set()
        for position, entry in enumerate(items, start=1):
            if not isinstance(entry, dict):
                assessment.delete()
                return Response({"items": "Each item must contain a question ID and optional marks."}, status=400)
            try:
                question_id = int(entry.get("question_id"))
            except (TypeError, ValueError):
                assessment.delete()
                return Response({"items": "Each item must contain a valid question ID."}, status=400)
            if question_id in seen:
                assessment.delete()
                return Response({"items": "A question cannot appear more than once."}, status=400)
            seen.add(question_id)
            question = Question.objects.filter(
                pk=question_id, school_id=user.school_id, subject=fields["subject"],
                status=Question.Status.ACTIVE,
            ).first()
            if not question or question.grade_id not in (None, fields["grade"].id):
                assessment.delete()
                return Response({"items": f"Question {question_id} is not available for this subject and grade."}, status=400)
            if user.role == "teacher" and question.created_by_id != user.id:
                assessment.delete()
                return Response({"items": "Teachers may only use questions they created."}, status=403)
            try:
                marks = Decimal(str(entry.get("marks") or question.default_marks))
                if marks <= 0:
                    raise InvalidOperation
            except (InvalidOperation, TypeError, ValueError):
                assessment.delete()
                return Response({"items": "Question marks must be positive numbers."}, status=400)
            AssessmentQuestion.objects.create(assessment=assessment, question=question, position=position, marks=marks)
        assessment.total_marks = sum(
            (item.marks or item.question.default_marks for item in assessment.items.select_related("question")),
            Decimal("0"),
        )
        assessment.save(update_fields=["total_marks", "updated_at"])
        AuditEvent.objects.create(actor=user, school=user.school, action="assessment.created",
                                  target_type="Assessment", target_id=str(assessment.id),
                                  metadata={"question_count": len(items), "total_marks": str(assessment.total_marks)})
        return Response(assessment_payload(assessment, include_keys=True), status=201)


class QuestionActivateView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def post(self, request, question_id):
        question = get_object_or_404(Question, pk=question_id, school_id=request.user.school_id)
        if not can_manage_question(request.user, question):
            return Response({"detail": "You cannot manage this question."}, status=403)
        question.status = Question.Status.ACTIVE
        question.save(update_fields=["status", "updated_at"])
        return Response(question_payload(question))


class AssessmentPublishView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def post(self, request, assessment_id):
        assessment = get_object_or_404(
            Assessment.objects.prefetch_related("items__question"),
            pk=assessment_id, school_id=request.user.school_id,
        )
        if not can_manage_assessment(request.user, assessment):
            return Response({"detail": "You cannot manage this assessment."}, status=403)
        if assessment.status != Assessment.Status.DRAFT:
            return Response({"detail": "Only draft assessments can be published."}, status=409)
        if not assessment.items.exists():
            return Response({"detail": "Add at least one question before publishing."}, status=400)
        if assessment.items.exclude(question__status=Question.Status.ACTIVE).exists():
            return Response({"detail": "All questions must be active before publishing."}, status=400)
        assessment.status = Assessment.Status.PUBLISHED
        assessment.save(update_fields=["status", "updated_at"])
        AuditEvent.objects.create(actor=request.user, school=request.user.school, action="assessment.published",
                                  target_type="Assessment", target_id=str(assessment.id))
        return Response(assessment_payload(assessment, include_keys=False))


class AvailableAssessmentsView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        if request.user.role != "student":
            return Response({"detail": "Student access is required."}, status=403)
        now = timezone.now()
        class_ids = academic.Enrollment.objects.filter(
            school_id=request.user.school_id, student=request.user,
            status=academic.Enrollment.Status.ACTIVE,
        ).values_list("class_group_id", flat=True)
        assessments = Assessment.objects.filter(
            school_id=request.user.school_id, class_group_id__in=class_ids,
            status=Assessment.Status.PUBLISHED,
        ).filter(Q(opens_at__isnull=True) | Q(opens_at__lte=now)).filter(
            Q(closes_at__isnull=True) | Q(closes_at__gt=now)
        ).select_related("subject", "grade", "class_group", "academic_year")
        results = []
        for item in assessments:
            attempts = item.attempts.filter(student=request.user)
            completed = attempts.exclude(status=AssessmentAttempt.Status.IN_PROGRESS).count()
            in_progress = attempts.filter(status=AssessmentAttempt.Status.IN_PROGRESS).first()
            if completed >= item.max_attempts and not in_progress:
                continue
            data = assessment_payload(item, include_questions=False)
            data["completed_attempts"] = completed
            data["in_progress_attempt_id"] = in_progress.id if in_progress else None
            results.append(data)
        return Response(results)


class AssessmentStartView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def post(self, request, assessment_id):
        user = request.user
        if user.role != "student":
            return Response({"detail": "Student access is required."}, status=403)
        assessment = get_object_or_404(
            Assessment.objects.prefetch_related("items__question"),
            pk=assessment_id, school_id=user.school_id, status=Assessment.Status.PUBLISHED,
        )
        enrolled = academic.Enrollment.objects.filter(
            school_id=user.school_id, student=user, class_group=assessment.class_group,
            status=academic.Enrollment.Status.ACTIVE,
        ).exists()
        now = timezone.now()
        if not enrolled:
            return Response({"detail": "You are not enrolled in this assessment's class."}, status=403)
        if assessment.opens_at and now < assessment.opens_at:
            return Response({"detail": "This assessment has not opened yet."}, status=409)
        if assessment.closes_at and now >= assessment.closes_at:
            return Response({"detail": "This assessment is closed."}, status=409)
        with transaction.atomic():
            existing = AssessmentAttempt.objects.filter(
                assessment=assessment, student=user, status=AssessmentAttempt.Status.IN_PROGRESS
            ).first()
            if existing:
                attempt = existing
            else:
                completed = AssessmentAttempt.objects.filter(
                    assessment=assessment, student=user
                ).exclude(status=AssessmentAttempt.Status.IN_PROGRESS).count()
                if completed >= assessment.max_attempts:
                    return Response({"detail": "You have used all permitted attempts."}, status=409)
                attempt_no = (AssessmentAttempt.objects.filter(
                    assessment=assessment, student=user
                ).aggregate(value=Max("attempt_number"))["value"] or 0) + 1
                attempt = AssessmentAttempt.objects.create(
                    school=user.school, assessment=assessment, student=user, attempt_number=attempt_no
                )
                AssessmentResponse.objects.bulk_create([
                    AssessmentResponse(attempt=attempt, assessment_question=item)
                    for item in assessment.items.all()
                ])
        return Response({
            "attempt_id": attempt.id,
            "attempt_number": attempt.attempt_number,
            "started_at": attempt.started_at,
            "duration_minutes": assessment.duration_minutes,
            "closes_at": assessment.closes_at,
            "assessment": assessment_payload(assessment, include_questions=True, include_keys=False),
            "responses": [{
                "assessment_question_id": row.assessment_question_id,
                "answer": row.answer,
            } for row in attempt.responses.all()],
        })


class AssessmentSubmitView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def post(self, request, attempt_id):
        attempt = get_object_or_404(
            AssessmentAttempt.objects.select_related("assessment", "student"),
            pk=attempt_id, school_id=request.user.school_id, student=request.user,
        )
        if request.user.role != "student":
            return Response({"detail": "Student access is required."}, status=403)
        if attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
            return Response({"detail": "This attempt has already been submitted."}, status=409)
        now = timezone.now()
        deadlines = []
        if attempt.assessment.duration_minutes:
            deadlines.append(attempt.started_at + timezone.timedelta(minutes=attempt.assessment.duration_minutes))
        if attempt.assessment.closes_at:
            deadlines.append(attempt.assessment.closes_at)
        if deadlines and now >= min(deadlines):
            attempt.submitted_at = min(deadlines)
            for row in attempt.responses.select_related("assessment_question__question"):
                question = row.assessment_question.question
                if question.question_type in (Question.Type.MULTIPLE_CHOICE, Question.Type.TRUE_FALSE, Question.Type.SHORT_ANSWER):
                    row.awarded_marks = Decimal("0")
                    row.auto_marked = True
                    row.save(update_fields=["awarded_marks", "auto_marked"])
            attempt.status = AssessmentAttempt.Status.MARKED if not attempt.responses.filter(awarded_marks__isnull=True).exists() else AssessmentAttempt.Status.SUBMITTED
            if attempt.status == AssessmentAttempt.Status.MARKED:
                attempt.score = sum((row.awarded_marks or Decimal("0") for row in attempt.responses.all()), Decimal("0"))
                attempt.marked_at = attempt.submitted_at
            attempt.save(update_fields=["submitted_at", "status", "score", "marked_at"])
            return Response({"detail": "The assessment time limit has expired. Your attempt has been closed.", "status": attempt.status}, status=409)
        submitted = request.data.get("responses", [])
        if not isinstance(submitted, list):
            return Response({"responses": "Provide a list of answers."}, status=400)
        by_id = {row.assessment_question_id: row for row in attempt.responses.select_related(
            "assessment_question__question"
        )}
        for entry in submitted:
            if not isinstance(entry, dict):
                return Response({"responses": "Each answer must include a question ID and answer."}, status=400)
            try:
                item_id = int(entry.get("assessment_question_id"))
            except (TypeError, ValueError):
                return Response({"responses": "Invalid assessment question ID."}, status=400)
            response_row = by_id.get(item_id)
            if not response_row:
                return Response({"responses": "An answer refers to a question outside this attempt."}, status=400)
            response_row.answer = entry.get("answer")
            q = response_row.assessment_question.question
            max_marks = response_row.assessment_question.marks or q.default_marks
            correct = False
            auto_mark = q.question_type in (Question.Type.MULTIPLE_CHOICE, Question.Type.TRUE_FALSE, Question.Type.SHORT_ANSWER)
            if auto_mark:
                expected = q.answer_key
                actual = response_row.answer
                if q.question_type == Question.Type.SHORT_ANSWER:
                    accepted = expected if isinstance(expected, list) else [expected]
                    correct = isinstance(actual, str) and any(
                        actual.strip().casefold() == str(value).strip().casefold() for value in accepted
                    )
                elif q.question_type == Question.Type.TRUE_FALSE and isinstance(actual, str):
                    correct = actual.strip().lower() == ("true" if expected else "false")
                else:
                    correct = actual == expected
                response_row.awarded_marks = max_marks if correct else Decimal("0")
                response_row.auto_marked = True
            response_row.save(update_fields=["answer", "awarded_marks", "auto_marked"])
        attempt.submitted_at = now
        all_marked = not attempt.responses.filter(awarded_marks__isnull=True).exists()
        attempt.status = AssessmentAttempt.Status.MARKED if all_marked else AssessmentAttempt.Status.SUBMITTED
        if all_marked:
            attempt.score = sum((r.awarded_marks or Decimal("0") for r in attempt.responses.all()), Decimal("0"))
            attempt.marked_at = now
        attempt.save(update_fields=["submitted_at", "status", "score", "marked_at"])
        AuditEvent.objects.create(actor=request.user, school=request.user.school, action="assessment.submitted",
                                  target_type="AssessmentAttempt", target_id=str(attempt.id),
                                  metadata={"assessment_id": attempt.assessment_id, "status": attempt.status})
        return Response({
            "attempt_id": attempt.id, "status": attempt.status,
            "score": str(attempt.score) if attempt.score is not None else None,
            "total_marks": str(attempt.assessment.total_marks),
            "awaiting_manual_marking": attempt.status == AssessmentAttempt.Status.SUBMITTED,
        })


class AssessmentMarkView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def post(self, request, attempt_id):
        attempt = get_object_or_404(
            AssessmentAttempt.objects.select_related("assessment"),
            pk=attempt_id, school_id=request.user.school_id,
        )
        if not can_manage_assessment(request.user, attempt.assessment):
            return Response({"detail": "You cannot mark this assessment."}, status=403)
        if attempt.status == AssessmentAttempt.Status.IN_PROGRESS:
            return Response({"detail": "The learner has not submitted this attempt."}, status=409)
        marks = request.data.get("responses", [])
        if not isinstance(marks, list):
            return Response({"responses": "Provide a list of marked responses."}, status=400)
        validated_marks = []
        seen_response_ids = set()
        for entry in marks:
            if not isinstance(entry, dict) or not entry.get("response_id"):
                return Response({"responses": "Each mark must contain a response ID and awarded marks."}, status=400)
            try:
                response_id = int(entry["response_id"])
            except (TypeError, ValueError):
                return Response({"responses": "Response IDs must be valid numbers."}, status=400)
            if response_id in seen_response_ids:
                return Response({"responses": "A response can only be marked once per request."}, status=400)
            seen_response_ids.add(response_id)
            row = get_object_or_404(
                AssessmentResponse.objects.select_related("assessment_question__question"),
                pk=response_id, attempt=attempt,
            )
            try:
                awarded = Decimal(str(entry.get("awarded_marks")))
            except (InvalidOperation, TypeError, ValueError):
                return Response({"awarded_marks": "Enter a valid mark."}, status=400)
            maximum = row.assessment_question.marks or row.assessment_question.question.default_marks
            if awarded < 0 or awarded > maximum:
                return Response({"awarded_marks": f"Marks must be between 0 and {maximum}."}, status=400)
            validated_marks.append((row, awarded, str(entry.get("feedback", ""))[:2000]))
        with transaction.atomic():
            for row, awarded, feedback in validated_marks:
                row.awarded_marks = awarded
                row.marker_feedback = feedback
                row.auto_marked = False
                row.marked_by = request.user
                row.save(update_fields=["awarded_marks", "marker_feedback", "auto_marked", "marked_by"])
            if not attempt.responses.filter(awarded_marks__isnull=True).exists():
                attempt.score = sum((r.awarded_marks or Decimal("0") for r in attempt.responses.all()), Decimal("0"))
                attempt.status = AssessmentAttempt.Status.MARKED
                attempt.marked_at = timezone.now()
                attempt.save(update_fields=["score", "status", "marked_at"])
        AuditEvent.objects.create(actor=request.user, school=request.user.school, action="assessment.marked",
                                  target_type="AssessmentAttempt", target_id=str(attempt.id))
        return Response({"attempt_id": attempt.id, "status": attempt.status,
                         "score": str(attempt.score) if attempt.score is not None else None,
                         "total_marks": str(attempt.assessment.total_marks)})


class AssessmentResultsView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request, assessment_id=None):
        user = request.user
        queryset = AssessmentAttempt.objects.filter(school_id=user.school_id).select_related(
            "assessment", "assessment__subject", "assessment__class_group", "student"
        ).prefetch_related("responses__assessment_question__question")
        if user.role == "student":
            queryset = queryset.filter(student=user)
            if assessment_id:
                queryset = queryset.filter(assessment_id=assessment_id)
        elif user.role == "parent":
            child_ids = academic.ParentStudentLink.objects.filter(
                school_id=user.school_id, parent=user
            ).values_list("student_id", flat=True)
            queryset = queryset.filter(student_id__in=child_ids)
            if assessment_id:
                queryset = queryset.filter(assessment_id=assessment_id)
        elif is_assessment_manager(user):
            if assessment_id:
                assessment = get_object_or_404(Assessment, pk=assessment_id, school_id=user.school_id)
                if not can_manage_assessment(user, assessment):
                    return Response({"detail": "You cannot view these results."}, status=403)
                queryset = queryset.filter(assessment=assessment)
            elif user.role == "teacher":
                queryset = queryset.filter(assessment__created_by=user)
        else:
            return Response({"detail": "Assessment result access is required."}, status=403)
        output = []
        for attempt in queryset.order_by("-started_at")[:300]:
            output.append({
                "id": attempt.id, "assessment_id": attempt.assessment_id,
                "assessment_title": attempt.assessment.title,
                "subject": attempt.assessment.subject.name,
                "class_name": attempt.assessment.class_group.name,
                "student_id": attempt.student_id,
                "student_name": attempt.student.get_full_name() or attempt.student.username,
                "attempt_number": attempt.attempt_number,
                "status": attempt.status,
                "score": str(attempt.score) if attempt.score is not None else None,
                "total_marks": str(attempt.assessment.total_marks),
                "submitted_at": attempt.submitted_at,
                "responses": [{
                    "id": row.id,
                    "question": row.assessment_question.question.prompt,
                    "answer": row.answer,
                    "awarded_marks": str(row.awarded_marks) if row.awarded_marks is not None else None,
                    "maximum_marks": str(row.assessment_question.marks or row.assessment_question.question.default_marks),
                    "feedback": row.marker_feedback,
                    "auto_marked": row.auto_marked,
                } for row in attempt.responses.all()],
            })
        return Response(output)
