from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from .models import School, ReportCard, ReportCardSubjectResult
from .academic_models import AcademicYear, Term, Curriculum, EducationLevel, Grade, Subject, ClassGroup, Enrollment, TeacherAllocation, ParentStudentLink
from .grading_models import GradingScale


class Phase21GradingAndPrintTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Phase 21 School", slug="phase-21-school", contact_email="office@phase21.test", status=School.Status.APPROVED)
        self.other = School.objects.create(name="Other Phase 21", slug="other-phase-21", contact_email="other@phase21.test", status=School.Status.APPROVED)
        self.admin = User.objects.create_user(username="phase21admin", email="admin@phase21.test", password="Strong-admin-pass-123", role=User.Role.SCHOOL_ADMIN, school=self.school)
        self.teacher = User.objects.create_user(username="phase21teacher", email="teacher@phase21.test", password="Strong-teacher-pass-123", role=User.Role.TEACHER, school=self.school)
        self.student = User.objects.create_user(username="phase21student", email="student@phase21.test", password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.school)
        self.parent = User.objects.create_user(username="phase21parent", email="parent@phase21.test", password="Strong-parent-pass-123", role=User.Role.PARENT, school=self.school)
        self.year = AcademicYear.objects.create(school=self.school, name="2027", start_date=date(2027, 1, 1), end_date=date(2027, 12, 31), is_current=True)
        self.term = Term.objects.create(school=self.school, academic_year=self.year, name="Term 1", sequence=1, start_date=date(2027, 1, 1), end_date=date(2027, 4, 30))
        curriculum = Curriculum.objects.create(school=self.school, name="ZIMSEC", code="zimsec")
        level = EducationLevel.objects.create(school=self.school, curriculum=curriculum, name="O Level")
        grade = Grade.objects.create(school=self.school, level=level, name="Form 4")
        self.subject = Subject.objects.create(school=self.school, curriculum=curriculum, name="Mathematics")
        self.group = ClassGroup.objects.create(school=self.school, academic_year=self.year, grade=grade, name="Form 4A")
        TeacherAllocation.objects.create(school=self.school, teacher=self.teacher, class_group=self.group, subject=self.subject)
        Enrollment.objects.create(school=self.school, student=self.student, class_group=self.group, enrolled_on=date(2027, 1, 10))
        ParentStudentLink.objects.create(school=self.school, parent=self.parent, student=self.student)
        self.card = ReportCard.objects.create(school=self.school, student=self.student, class_group=self.group, academic_year=self.year, term=self.term, status=ReportCard.Status.PUBLISHED)

    def test_school_admin_can_create_custom_scale_and_default(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post("/api/schools/grading-scales/", {
            "name": "School scale", "is_default": True,
            "bands": [
                {"label": "Pass", "minimum_percentage": 50, "maximum_percentage": 100, "is_passing": True},
                {"label": "Fail", "minimum_percentage": 0, "maximum_percentage": 49.99, "is_passing": False},
            ],
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(GradingScale.objects.get(school=self.school).is_default)

    def test_overlapping_bands_are_rejected(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post("/api/schools/grading-scales/", {
            "name": "Invalid scale", "bands": [
                {"label": "A", "minimum_percentage": 70, "maximum_percentage": 100},
                {"label": "B", "minimum_percentage": 50, "maximum_percentage": 75},
            ],
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_teacher_cannot_configure_grading_scale(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.post("/api/schools/grading-scales/", {"name": "No", "bands": []}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_print_view_allows_linked_parent_and_hides_foreign_tenant(self):
        ReportCardSubjectResult.objects.create(report_card=self.card, subject=self.subject, marks_obtained=Decimal("75"), maximum_marks=Decimal("100"), entered_by=self.teacher)
        self.client.force_authenticate(self.parent)
        allowed = self.client.get(f"/api/schools/report-cards/{self.card.id}/print/")
        self.assertEqual(allowed.status_code, 200)
        self.assertIn("75.00%", allowed.content.decode())
        foreign_parent = User.objects.create_user(username="unlinkedparent", email="unlinked@phase21.test", password="Strong-parent-pass-123", role=User.Role.PARENT, school=self.other)
        self.client.force_authenticate(foreign_parent)
        denied = self.client.get(f"/api/schools/report-cards/{self.card.id}/print/")
        self.assertEqual(denied.status_code, 404)

    def test_student_cannot_print_draft(self):
        self.card.status = ReportCard.Status.DRAFT
        self.card.save(update_fields=["status"])
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get(f"/api/schools/report-cards/{self.card.id}/print/").status_code, 404)

    def test_teacher_analytics_is_limited_to_allocated_classes(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.get("/api/schools/academic/performance-analytics/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["classes"], [])
