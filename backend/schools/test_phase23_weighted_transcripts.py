from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from .models import School, ReportCard, ReportCardSubjectResult
from .academic_models import AcademicYear, Term, Curriculum, EducationLevel, Grade, Subject, ClassGroup, Enrollment, TeacherAllocation
from .assessment_models import Assessment, AssessmentItem, AssessmentAttempt, AssessmentQuestion
from .phase23_models import ReportCardAssessmentWeight, ReportCardTranscriptSignature


class Phase23WeightedTranscriptTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Phase 23 School", slug="phase23-school", contact_email="office@phase23.test", status=School.Status.APPROVED)
        self.admin = User.objects.create_user(username="phase23admin", email="admin@phase23.test", password="Strong-admin-pass-123", role=User.Role.SCHOOL_ADMIN, school=self.school)
        self.teacher = User.objects.create_user(username="phase23teacher", email="teacher@phase23.test", password="Strong-teacher-pass-123", role=User.Role.TEACHER, school=self.school)
        self.student = User.objects.create_user(username="phase23student", email="student@phase23.test", password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.school)
        self.year = AcademicYear.objects.create(school=self.school, name="2027", start_date=date(2027, 1, 1), end_date=date(2027, 12, 31), is_current=True)
        self.term = Term.objects.create(school=self.school, academic_year=self.year, name="Term 1", sequence=1, start_date=date(2027, 1, 1), end_date=date(2027, 4, 30))
        curriculum = Curriculum.objects.create(school=self.school, name="ZIMSEC", code="zimsec")
        level = EducationLevel.objects.create(school=self.school, curriculum=curriculum, name="O Level")
        grade = Grade.objects.create(school=self.school, level=level, name="Form 4")
        self.subject = Subject.objects.create(school=self.school, curriculum=curriculum, name="Mathematics")
        self.group = ClassGroup.objects.create(school=self.school, academic_year=self.year, grade=grade, name="Form 4A")
        TeacherAllocation.objects.create(school=self.school, teacher=self.teacher, class_group=self.group, subject=self.subject)
        Enrollment.objects.create(school=self.school, student=self.student, class_group=self.group, enrolled_on=date(2027, 1, 10))
        self.card = ReportCard.objects.create(school=self.school, student=self.student, class_group=self.group, academic_year=self.year, term=self.term)
        self.question = AssessmentQuestion.objects.create(school=self.school, subject=self.subject, created_by=self.teacher, question_type="short", prompt="Explain", default_marks=10)

    def make_attempt(self, kind, score, maximum):
        assessment = Assessment.objects.create(school=self.school, title=f"{kind} assessment", assessment_type=kind, subject=self.subject, grade=self.group.grade, class_group=self.group, academic_year=self.year, created_by=self.teacher, status=Assessment.Status.PUBLISHED)
        AssessmentItem.objects.create(assessment=assessment, question=self.question, sequence=1, marks=maximum)
        term_date = self.term.start_date + timedelta(days=10)
        Assessment.objects.filter(pk=assessment.pk).update(
            created_at=timezone.make_aware(datetime.combine(term_date, time(9, 0)))
        )
        return AssessmentAttempt.objects.create(school=self.school, assessment=assessment, student=self.student, status=AssessmentAttempt.Status.MARKED, score=score)

    def test_weighted_aggregation_uses_configured_weights_and_marked_attempts(self):
        ReportCardAssessmentWeight.objects.create(school=self.school, class_group=self.group, term=self.term, subject=self.subject, assessment_type="test", weight_percentage=Decimal("40"))
        ReportCardAssessmentWeight.objects.create(school=self.school, class_group=self.group, term=self.term, subject=self.subject, assessment_type="exam", weight_percentage=Decimal("60"))
        self.make_attempt("test", Decimal("8"), 10)
        self.make_attempt("exam", Decimal("18"), 20)
        self.client.force_authenticate(self.teacher)
        response = self.client.post("/api/schools/report-cards/aggregate-assessments/", {"report_card_id": self.card.id, "subject_id": self.subject.id}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(Decimal(response.data["marks_obtained"]), Decimal("86.00"))
        self.assertEqual(ReportCardSubjectResult.objects.get(report_card=self.card).maximum_marks, Decimal("100"))

    def test_weighted_aggregation_excludes_assessments_created_outside_report_card_term(self):
        ReportCardAssessmentWeight.objects.create(
            school=self.school, class_group=self.group, term=self.term, subject=self.subject,
            assessment_type="test", weight_percentage=Decimal("100"),
        )
        self.make_attempt("test", Decimal("8"), 10)
        later_attempt = self.make_attempt("test", Decimal("0"), 10)
        later_term_date = self.term.end_date + timedelta(days=1)
        Assessment.objects.filter(pk=later_attempt.assessment_id).update(
            created_at=timezone.make_aware(datetime.combine(later_term_date, time(9, 0)))
        )
        self.client.force_authenticate(self.teacher)
        response = self.client.post(
            "/api/schools/report-cards/aggregate-assessments/",
            {"report_card_id": self.card.id, "subject_id": self.subject.id},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(Decimal(response.data["marks_obtained"]), Decimal("80.00"))
        self.assertEqual(response.data["breakdown"][0]["assessments_count"], 1)

    def test_weights_must_total_100_and_admin_only(self):
        self.client.force_authenticate(self.teacher)
        payload = {"class_group_id": self.group.id, "term_id": self.term.id, "subject_id": self.subject.id,
                   "weights": [{"assessment_type": "test", "weight_percentage": "50"}]}
        self.assertEqual(self.client.post("/api/schools/report-cards/assessment-weights/", payload, format="json").status_code, 403)
        self.client.force_authenticate(self.admin)
        response = self.client.post("/api/schools/report-cards/assessment-weights/", payload, format="json")
        self.assertEqual(response.status_code, 400)

    def test_admin_signs_published_transcript_and_student_can_verify(self):
        self.card.status = ReportCard.Status.PUBLISHED
        self.card.save(update_fields=["status"])
        ReportCardSubjectResult.objects.create(report_card=self.card, subject=self.subject, marks_obtained=Decimal("75"), maximum_marks=Decimal("100"), entered_by=self.teacher)
        self.client.force_authenticate(self.admin)
        signed = self.client.post(f"/api/schools/report-cards/{self.card.id}/sign/", {}, format="json")
        self.assertEqual(signed.status_code, 201, signed.data)
        self.assertEqual(ReportCardTranscriptSignature.objects.filter(report_card=self.card).count(), 1)
        self.client.force_authenticate(self.student)
        verified = self.client.get(f"/api/schools/report-cards/{self.card.id}/signature/")
        self.assertEqual(verified.status_code, 200, verified.data)
        self.assertTrue(verified.data["valid"])

    def test_transcript_tampering_is_detected_and_signature_cannot_be_replaced(self):
        self.card.status = ReportCard.Status.PUBLISHED
        self.card.save(update_fields=["status"])
        ReportCardSubjectResult.objects.create(report_card=self.card, subject=self.subject, marks_obtained=Decimal("75"), maximum_marks=Decimal("100"), entered_by=self.teacher)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post(f"/api/schools/report-cards/{self.card.id}/sign/", {}, format="json").status_code, 201)
        ReportCard.objects.filter(id=self.card.id).update(headmaster_comment="Tampered")
        self.client.force_authenticate(self.student)
        verified = self.client.get(f"/api/schools/report-cards/{self.card.id}/signature/")
        self.assertFalse(verified.data["valid"])
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post(f"/api/schools/report-cards/{self.card.id}/sign/", {}, format="json").status_code, 409)
