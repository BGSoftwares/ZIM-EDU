from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone, dateparse
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsApprovedSchoolMember
from accounts.audit import record_audit_event
from .academic_models import Enrollment, ParentStudentLink, TeacherAllocation, Subject
from .assessment_models import Assessment, AssessmentAttempt, AssessmentItem, AssessmentQuestion, AssessmentResponse
from .entitlements import entitlement_error


def _school_admin(user):
    return user.role == "school_admin"


def _teacher(user):
    return user.role == "teacher"


def _teacher_has_allocation(user, subject_id, class_id=None):
    qs = TeacherAllocation.objects.filter(school_id=user.school_id, teacher=user, subject_id=subject_id)
    if class_id:
        qs = qs.filter(class_group_id=class_id)
    return qs.exists()


def _question_data(question, include_key=False):
    data = {
        "id": question.id, "subject": question.subject_id, "subject_name": question.subject.name,
        "topic": question.topic_id, "question_type": question.question_type, "prompt": question.prompt,
        "options": question.options, "default_marks": question.default_marks,
        "difficulty": question.difficulty,
    }
    if include_key:
        data.update({"correct_option": question.correct_option, "answer_key": question.answer_key,
                     "explanation": question.explanation})
    return data


def _assessment_data(assessment, include_private=False):
    items = assessment.items.select_related("question", "question__subject", "question__topic").all()
    total = sum(item.marks for item in items)
    return {
        "id": assessment.id, "title": assessment.title, "instructions": assessment.instructions,
        "assessment_type": assessment.assessment_type, "status": assessment.status,
        "subject": assessment.subject_id, "subject_name": assessment.subject.name,
        "grade": assessment.grade_id, "grade_name": assessment.grade.name,
        "class_group": assessment.class_group_id, "class_name": assessment.class_group.name,
        "academic_year": assessment.academic_year.name, "duration_minutes": assessment.duration_minutes,
        "opens_at": assessment.opens_at, "closes_at": assessment.closes_at,
        "total_marks": total, "question_count": items.count(),
        "questions": [{"id": item.id, "sequence": item.sequence, "marks": item.marks,
                       "question": _question_data(item.question, include_private)} for item in items],
        "created_at": assessment.created_at,
    }


def _can_manage_assessment(user, assessment):
    if user.school_id != assessment.school_id:
        return False
    if _school_admin(user):
        return True
    return _teacher(user) and assessment.created_by_id == user.id and _teacher_has_allocation(
        user, assessment.subject_id, assessment.class_group_id
    )


def _student_can_access(user, assessment):
    return bool(
        user.role == "student" and user.school_id == assessment.school_id
        and assessment.status == Assessment.Status.PUBLISHED
        and Enrollment.objects.filter(
            school_id=user.school_id, student=user, class_group_id=assessment.class_group_id,
            status=Enrollment.Status.ACTIVE,
        ).exists()
    )


class AssessmentQuestionListCreateView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        if request.user.role not in ("teacher", "school_admin"):
            return Response({"detail": "Teacher or school administrator access is required."}, status=403)
        qs = AssessmentQuestion.objects.filter(school_id=request.user.school_id, is_active=True).select_related("subject", "topic")
        if _teacher(request.user):
            qs = qs.filter(subject__teacher_allocations__teacher=request.user).distinct()
        subject = request.query_params.get("subject")
        if subject:
            qs = qs.filter(subject_id=subject)
        return Response([_question_data(item, include_key=True) for item in qs])

    def post(self, request):
        user = request.user
        if user.role not in ("teacher", "school_admin"):
            return Response({"detail": "Teacher or school administrator access is required."}, status=403)
        blocked = entitlement_error(user.school_id, "assessments")
        if blocked:
            return blocked
        subject_id = request.data.get("subject")
        subject = Subject.objects.filter(
            id=subject_id, school_id=user.school_id
        ).first()
        if not subject:
            return Response({"subject": "Select a subject belonging to your school."}, status=400)
        if _teacher(user) and not _teacher_has_allocation(user, subject.id):
            return Response({"detail": "You can only add questions to subjects allocated to you."}, status=403)
        topic = None
        topic_id = request.data.get("topic")
        if topic_id:
            from .academic_models import Topic
            topic = Topic.objects.filter(id=topic_id, school_id=user.school_id, subject=subject).first()
            if not topic:
                return Response({"topic": "Select a topic belonging to this subject and school."}, status=400)
        qtype = request.data.get("question_type", "mcq")
        options = request.data.get("options") or []
        correct = str(request.data.get("correct_option", ""))
        if qtype not in AssessmentQuestion.Type.values:
            return Response({"question_type": "Unsupported question type."}, status=400)
        if not str(request.data.get("prompt", "")).strip():
            return Response({"prompt": "Question text is required."}, status=400)
        if qtype == AssessmentQuestion.Type.MULTIPLE_CHOICE:
            if not isinstance(options, list) or len(options) < 2 or len(options) > 8 or any(not isinstance(option, str) or not option.strip() for option in options) or not correct.isdigit() or int(correct) >= len(options):
                return Response({"options": "Provide at least two options and a valid correct option index."}, status=400)
        try:
            marks = int(request.data.get("default_marks", 1))
            if marks < 1 or marks > 1000:
                raise ValueError
        except (TypeError, ValueError):
            return Response({"default_marks": "Marks must be between 1 and 1000."}, status=400)
        difficulty = request.data.get("difficulty", "standard")
        if difficulty not in AssessmentQuestion.Difficulty.values:
            return Response({"difficulty": "Choose foundation, standard or advanced."}, status=400)
        question = AssessmentQuestion.objects.create(
            school=user.school, subject=subject, topic=topic, created_by=user, question_type=qtype,
            prompt=str(request.data["prompt"]).strip(), options=options if qtype == "mcq" else [],
            correct_option=correct if qtype == "mcq" else "",
            answer_key=str(request.data.get("answer_key", "")),
            explanation=str(request.data.get("explanation", "")), default_marks=marks,
            difficulty=difficulty,
        )
        record_audit_event(action="assessment.question.created", actor=user, school=user.school, target=question, request=request)
        return Response(_question_data(question, include_key=True), status=201)


class AssessmentListCreateView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        user = request.user
        qs = Assessment.objects.filter(school_id=user.school_id).select_related(
            "subject", "grade", "class_group", "academic_year"
        ).prefetch_related("items__question")
        if user.role == "student":
            qs = qs.filter(status=Assessment.Status.PUBLISHED, class_group__enrollments__student=user,
                           class_group__enrollments__status=Enrollment.Status.ACTIVE).distinct()
        elif _teacher(user):
            qs = qs.filter(created_by=user)
        elif not _school_admin(user):
            return Response({"detail": "Assessment access is not available for this role."}, status=403)
        return Response([_assessment_data(item) for item in qs])

    def post(self, request):
        blocked = entitlement_error(request.user.school_id, "assessments")
        if blocked:
            return blocked
        user = request.user
        if user.role not in ("teacher", "school_admin"):
            return Response({"detail": "Teacher or school administrator access is required."}, status=403)
        from .academic_models import Subject, Grade, ClassGroup, AcademicYear
        subject = Subject.objects.filter(id=request.data.get("subject"), school_id=user.school_id).first()
        grade = Grade.objects.filter(id=request.data.get("grade"), school_id=user.school_id).first()
        group = ClassGroup.objects.filter(id=request.data.get("class_group"), school_id=user.school_id, is_active=True).first()
        year = AcademicYear.objects.filter(id=request.data.get("academic_year"), school_id=user.school_id).first()
        if not all((subject, grade, group, year)):
            return Response({"detail": "Choose a valid subject, grade, class and academic year from your school."}, status=400)
        if group.grade_id != grade.id or group.academic_year_id != year.id:
            return Response({"class_group": "The selected class must match the selected grade and academic year."}, status=400)
        if subject.curriculum_id != grade.level.curriculum_id:
            return Response({"subject": "The subject curriculum must match the selected grade curriculum."}, status=400)
        if _teacher(user) and not _teacher_has_allocation(user, subject.id, group.id):
            return Response({"detail": "You can only create assessments for your allocated subject and class."}, status=403)
        question_ids = request.data.get("question_ids")
        if not isinstance(question_ids, list) or not question_ids or not all(str(value).isdigit() for value in question_ids):
            return Response({"question_ids": "Add at least one valid question identifier."}, status=400)
        if len(set(map(str, question_ids))) != len(question_ids):
            return Response({"question_ids": "A question can only be added once to an assessment."}, status=400)
        questions = list(AssessmentQuestion.objects.filter(
            id__in=question_ids, school_id=user.school_id, subject=subject, is_active=True
        ))
        if len(questions) != len(set(question_ids)):
            return Response({"question_ids": "Every question must be active, belong to this school and match the assessment subject."}, status=400)
        assessment_type = request.data.get("assessment_type", "test")
        if assessment_type not in Assessment.Type.values:
            return Response({"assessment_type": "Choose practice, quiz, test or exam."}, status=400)
        title = str(request.data.get("title", "")).strip()
        if not title:
            return Response({"title": "Assessment title is required."}, status=400)
        opens_at = request.data.get("opens_at") or None
        closes_at = request.data.get("closes_at") or None
        if opens_at:
            opens_at = dateparse.parse_datetime(str(opens_at))
            if opens_at is None:
                return Response({"opens_at": "Enter a valid date and time."}, status=400)
            if timezone.is_naive(opens_at):
                opens_at = timezone.make_aware(opens_at)
        if closes_at:
            closes_at = dateparse.parse_datetime(str(closes_at))
            if closes_at is None:
                return Response({"closes_at": "Enter a valid date and time."}, status=400)
            if timezone.is_naive(closes_at):
                closes_at = timezone.make_aware(closes_at)
        if opens_at and closes_at and closes_at <= opens_at:
            return Response({"closes_at": "Closing time must be after opening time."}, status=400)
        try:
            duration = int(request.data.get("duration_minutes", 60))
            if duration < 1 or duration > 600:
                raise ValueError
        except (TypeError, ValueError):
            return Response({"duration_minutes": "Duration must be between 1 and 600 minutes."}, status=400)
        assessment = Assessment.objects.create(
            school=user.school, created_by=user, title=title,
            instructions=str(request.data.get("instructions", "")),
            assessment_type=assessment_type, subject=subject, grade=grade,
            class_group=group, academic_year=year, duration_minutes=duration,
            opens_at=opens_at, closes_at=closes_at,
        )
        for sequence, question in enumerate(questions, start=1):
            AssessmentItem.objects.create(assessment=assessment, question=question, sequence=sequence,
                                          marks=question.default_marks)
        record_audit_event(action="assessment.created", actor=user, school=user.school, target=assessment, request=request)
        return Response(_assessment_data(assessment), status=201)


class AssessmentPublishView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def post(self, request, assessment_id):
        assessment = Assessment.objects.filter(id=assessment_id, school_id=request.user.school_id).first()
        if not assessment or not _can_manage_assessment(request.user, assessment):
            return Response({"detail": "Assessment not found or access denied."}, status=404)
        if assessment.status == Assessment.Status.CLOSED:
            return Response({"detail": "A closed assessment cannot be republished."}, status=400)
        if not assessment.items.exists():
            return Response({"detail": "Add at least one question before publishing."}, status=400)
        if assessment.opens_at and assessment.closes_at and assessment.closes_at <= assessment.opens_at:
            return Response({"detail": "The closing time must be after the opening time."}, status=400)
        assessment.status = Assessment.Status.PUBLISHED
        assessment.save(update_fields=["status", "updated_at"])
        record_audit_event(action="assessment.published", actor=request.user, school=request.user.school, target=assessment, request=request)
        return Response(_assessment_data(assessment))


class AssessmentAttemptListCreateView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request, assessment_id):
        assessment = Assessment.objects.filter(id=assessment_id, school_id=request.user.school_id).first()
        if not assessment:
            return Response({"detail": "Assessment not found."}, status=404)
        user = request.user
        if _student_can_access(user, assessment):
            attempts = AssessmentAttempt.objects.filter(assessment=assessment, student=user)
        elif _can_manage_assessment(user, assessment):
            attempts = AssessmentAttempt.objects.filter(assessment=assessment).select_related("student")
        else:
            return Response({"detail": "You do not have access to these attempts."}, status=403)
        return Response([{
            "id": attempt.id, "student": attempt.student.get_full_name() or attempt.student.username,
            "status": attempt.status, "started_at": attempt.started_at, "submitted_at": attempt.submitted_at,
            "score": attempt.score,
        } for attempt in attempts])

    def post(self, request, assessment_id):
        user = request.user
        assessment = Assessment.objects.filter(id=assessment_id, school_id=user.school_id).first()
        if not assessment or not _student_can_access(user, assessment):
            return Response({"detail": "This assessment is not available to your account."}, status=404)
        now = timezone.now()
        if assessment.opens_at and now < assessment.opens_at:
            return Response({"detail": "This assessment has not opened yet."}, status=400)
        if assessment.closes_at and now > assessment.closes_at:
            return Response({"detail": "This assessment has closed."}, status=400)
        attempt, created = AssessmentAttempt.objects.get_or_create(
            school=user.school, assessment=assessment, student=user
        )
        if not created and attempt.status != AssessmentAttempt.Status.IN_PROGRESS:
            return Response({"detail": "You have already submitted this assessment.", "attempt_id": attempt.id}, status=409)
        if created:
            for item in assessment.items.all():
                AssessmentResponse.objects.create(attempt=attempt, item=item)
            record_audit_event(action="assessment.attempt.started", actor=user, school=user.school, target=attempt, request=request)
        return Response({
            "id": attempt.id, "status": attempt.status, "started_at": attempt.started_at,
            "deadline": min(
                attempt.started_at + timedelta(minutes=assessment.duration_minutes),
                assessment.closes_at
            ) if assessment.closes_at else attempt.started_at + timedelta(minutes=assessment.duration_minutes),
            "assessment": _assessment_data(assessment),
            "responses": [{"item_id": item.item_id, "answer_text": item.answer_text,
                           "selected_option": item.selected_option}
                          for item in attempt.responses.all()],
        }, status=201 if created else 200)


class AssessmentResponseView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def post(self, request, attempt_id):
        attempt = AssessmentAttempt.objects.filter(
            id=attempt_id, school_id=request.user.school_id, student=request.user,
            status=AssessmentAttempt.Status.IN_PROGRESS,
        ).select_related("assessment").first()
        if not attempt:
            return Response({"detail": "An active assessment attempt was not found."}, status=404)
        deadline = attempt.started_at + timedelta(minutes=attempt.assessment.duration_minutes)
        if attempt.assessment.closes_at:
            deadline = min(deadline, attempt.assessment.closes_at)
        if timezone.now() > deadline:
            return Response({"detail": "The assessment time has expired. Submit your attempt."}, status=400)
        item = AssessmentItem.objects.filter(
            id=request.data.get("item_id"), assessment=attempt.assessment
        ).select_related("question").first()
        if not item:
            return Response({"item_id": "Select a question from this assessment."}, status=400)
        response, _ = AssessmentResponse.objects.get_or_create(attempt=attempt, item=item)
        question = item.question
        answer_text = str(request.data.get("answer_text", ""))
        selected = str(request.data.get("selected_option", ""))
        if question.question_type == AssessmentQuestion.Type.MULTIPLE_CHOICE:
            if selected and (not selected.isdigit() or int(selected) >= len(question.options)):
                return Response({"selected_option": "Choose one of the listed options."}, status=400)
            response.selected_option = selected
            response.answer_text = ""
            response.awarded_marks = Decimal(item.marks if selected and selected == question.correct_option else 0)
            response.marked_at = timezone.now()
            response.marked_by = None
        else:
            response.answer_text = answer_text
            response.selected_option = ""
            response.awarded_marks = None
            response.marked_at = None
            response.marked_by = None
        response.save()
        return Response({"saved": True, "item_id": item.id})


class AssessmentSubmitView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    @transaction.atomic
    def post(self, request, attempt_id):
        attempt = AssessmentAttempt.objects.select_for_update().filter(
            id=attempt_id, school_id=request.user.school_id, student=request.user,
            status=AssessmentAttempt.Status.IN_PROGRESS,
        ).first()
        if not attempt:
            return Response({"detail": "An active attempt was not found."}, status=404)
        now = timezone.now()
        for response in attempt.responses.select_related("item__question"):
            if response.item.question.question_type == AssessmentQuestion.Type.MULTIPLE_CHOICE and response.awarded_marks is None:
                response.awarded_marks = Decimal("0")
                response.marked_at = now
                response.save(update_fields=["awarded_marks", "marked_at"])
        attempt.status = AssessmentAttempt.Status.SUBMITTED
        attempt.submitted_at = now
        pending_manual = attempt.responses.filter(awarded_marks__isnull=True).exists()
        if not pending_manual:
            attempt.score = attempt.responses.aggregate(total=Sum("awarded_marks"))["total"] or Decimal("0")
            attempt.status = AssessmentAttempt.Status.MARKED
        attempt.save(update_fields=["status", "submitted_at", "score"])
        record_audit_event(action="assessment.attempt.submitted", actor=request.user, school=request.user.school, target=attempt, request=request)
        return Response({"id": attempt.id, "status": attempt.status, "score": attempt.score,
                         "message": "Submitted. Written responses are awaiting teacher marking." if pending_manual else "Submitted and automatically marked."})


class AssessmentMarkView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    @transaction.atomic
    def post(self, request, attempt_id):
        attempt = AssessmentAttempt.objects.filter(
            id=attempt_id, school_id=request.user.school_id
        ).select_related("assessment").first()
        if not attempt or not _can_manage_assessment(request.user, attempt.assessment):
            return Response({"detail": "Attempt not found or access denied."}, status=404)
        if attempt.status == AssessmentAttempt.Status.IN_PROGRESS:
            return Response({"detail": "The learner must submit the attempt before marking."}, status=400)
        marks = request.data.get("responses", [])
        if not isinstance(marks, list):
            return Response({"responses": "Provide a list of marked responses."}, status=400)
        for entry in marks:
            response = AssessmentResponse.objects.filter(
                id=entry.get("response_id"), attempt=attempt
            ).select_related("item__question").first()
            if not response or response.item.question.question_type == AssessmentQuestion.Type.MULTIPLE_CHOICE:
                return Response({"responses": "Only written responses from this attempt can be marked."}, status=400)
            try:
                awarded = Decimal(str(entry.get("awarded_marks")))
            except Exception:
                return Response({"responses": "Each mark must be a valid number."}, status=400)
            if awarded < 0 or awarded > response.item.marks:
                return Response({"responses": f"Marks must be between 0 and {response.item.marks}."}, status=400)
            response.awarded_marks = awarded
            response.feedback = str(entry.get("feedback", ""))
            response.marked_by = request.user
            response.marked_at = timezone.now()
            response.save()
        if not attempt.responses.filter(awarded_marks__isnull=True).exists():
            attempt.score = attempt.responses.aggregate(total=Sum("awarded_marks"))["total"] or Decimal("0")
            attempt.status = AssessmentAttempt.Status.MARKED
            attempt.save(update_fields=["score", "status"])
        record_audit_event(action="assessment.attempt.marked", actor=request.user, school=request.user.school, target=attempt, request=request)
        return Response({"id": attempt.id, "status": attempt.status, "score": attempt.score})


class AssessmentAttemptDetailView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request, attempt_id):
        attempt = AssessmentAttempt.objects.filter(
            id=attempt_id, school_id=request.user.school_id
        ).select_related("assessment", "student").first()
        if not attempt:
            return Response({"detail": "Attempt not found."}, status=404)
        own = request.user.id == attempt.student_id
        manager = _can_manage_assessment(request.user, attempt.assessment)
        if not own and not manager:
            return Response({"detail": "You do not have access to this attempt."}, status=403)
        responses = []
        for response in attempt.responses.select_related("item__question").order_by("item__sequence"):
            responses.append({
                "id": response.id, "item_id": response.item_id,
                "question": _question_data(response.item.question, include_key=manager),
                "marks": response.item.marks, "answer_text": response.answer_text,
                "selected_option": response.selected_option,
                "awarded_marks": response.awarded_marks if manager or attempt.status == "marked" else None,
                "feedback": response.feedback if manager or attempt.status == "marked" else "",
            })
        return Response({
            "id": attempt.id, "status": attempt.status, "started_at": attempt.started_at,
            "submitted_at": attempt.submitted_at, "score": attempt.score if manager or attempt.status == "marked" else None,
            "assessment": _assessment_data(attempt.assessment), "responses": responses,
        })


class AssessmentResultsView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        user = request.user
        qs = AssessmentAttempt.objects.filter(school_id=user.school_id).select_related("assessment", "assessment__subject", "student")
        if user.role == "student":
            qs = qs.filter(student=user)
        elif user.role == "parent":
            linked_ids = ParentStudentLink.objects.filter(school_id=user.school_id, parent=user).values_list("student_id", flat=True)
            qs = qs.filter(student_id__in=linked_ids)
        elif _teacher(user):
            qs = qs.filter(assessment__created_by=user)
        elif not _school_admin(user):
            return Response({"detail": "Results access is not available for this role."}, status=403)
        return Response([{
            "attempt_id": item.id, "assessment_id": item.assessment_id,
            "assessment_title": item.assessment.title, "subject": item.assessment.subject.name,
            "student": item.student.get_full_name() or item.student.username,
            "status": item.status, "score": item.score,
            "total_marks": item.assessment.items.aggregate(total=Sum("marks"))["total"] or 0,
            "submitted_at": item.submitted_at,
        } for item in qs])
