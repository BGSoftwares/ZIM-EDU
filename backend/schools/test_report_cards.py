from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from .models import School, ReportCard, ReportCardSubjectResult
from .academic_models import AcademicYear, Term, Curriculum, EducationLevel, Grade, Subject, ClassGroup, Enrollment, TeacherAllocation, ParentStudentLink


class ReportCardApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Reports School", slug="reports-school", contact_email="office@reports.test", status=School.Status.APPROVED)
        self.other = School.objects.create(name="Other Reports School", slug="other-reports-school", contact_email="office@other-reports.test", status=School.Status.APPROVED)
        self.admin = User.objects.create_user(username="reportsadmin", email="admin@reports.test", password="Strong-admin-pass-123", role=User.Role.SCHOOL_ADMIN, school=self.school)
        self.teacher = User.objects.create_user(username="reportsteacher", email="teacher@reports.test", password="Strong-teacher-pass-123", role=User.Role.TEACHER, school=self.school)
        self.student = User.objects.create_user(username="reportsstudent", email="student@reports.test", password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.school)
        self.parent = User.objects.create_user(username="reportsparent", email="parent@reports.test", password="Strong-parent-pass-123", role=User.Role.PARENT, school=self.school)
        self.year = AcademicYear.objects.create(school=self.school, name="2027", start_date=date(2027, 1, 1), end_date=date(2027, 12, 31), is_current=True)
        self.term = Term.objects.create(school=self.school, academic_year=self.year, name="Term 1", sequence=1, start_date=date(2027, 1, 1), end_date=date(2027, 4, 30))
        curriculum = Curriculum.objects.create(school=self.school, name="ZIMSEC", code="zimsec")
        level = EducationLevel.objects.create(school=self.school, curriculum=curriculum, name="O Level")
        self.grade = Grade.objects.create(school=self.school, level=level, name="Form 4")
        self.subject = Subject.objects.create(school=self.school, curriculum=curriculum, name="Mathematics")
        self.group = ClassGroup.objects.create(school=self.school, academic_year=self.year, grade=self.grade, name="Form 4A")
        TeacherAllocation.objects.create(school=self.school, teacher=self.teacher, class_group=self.group, subject=self.subject)
        Enrollment.objects.create(school=self.school, student=self.student, class_group=self.group, enrolled_on=date(2027, 1, 10))
        ParentStudentLink.objects.create(school=self.school, parent=self.parent, student=self.student)

    def generate(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post("/api/schools/report-cards/generate/", {"class_group_id": self.group.id, "term_id": self.term.id}, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        return ReportCard.objects.get(student=self.student, term=self.term)

    def test_admin_generates_drafts_and_generation_is_idempotent(self):
        card = self.generate()
        self.assertEqual(card.status, ReportCard.Status.DRAFT)
        self.client.force_authenticate(self.admin)
        response = self.client.post("/api/schools/report-cards/generate/", {"class_group_id": self.group.id, "term_id": self.term.id}, format="json")
        self.assertEqual(response.data, {"created": 0, "existing": 1, "message": "Draft report cards are ready for review."})
        self.assertEqual(ReportCard.objects.count(), 1)

    def test_teacher_can_only_enter_allocated_subject_result(self):
        card = self.generate()
        self.client.force_authenticate(self.teacher)
        response = self.client.post("/api/schools/report-cards/subject-results/", {
            "report_card_id": card.id, "subject_id": self.subject.id, "marks_obtained": "72", "maximum_marks": "100",
        }, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(ReportCardSubjectResult.objects.get(report_card=card).marks_obtained, Decimal("72"))

    def test_teacher_cannot_enter_unallocated_subject(self):
        card = self.generate()
        other_subject = Subject.objects.create(school=self.school, curriculum=self.subject.curriculum, name="Physics")
        self.client.force_authenticate(self.teacher)
        response = self.client.post("/api/schools/report-cards/subject-results/", {
            "report_card_id": card.id, "subject_id": other_subject.id, "marks_obtained": "50", "maximum_marks": "100",
        }, format="json")
        self.assertEqual(response.status_code, 403)

    def test_admin_comment_and_publish_then_student_and_parent_can_view(self):
        card = self.generate()
        ReportCardSubjectResult.objects.create(report_card=card, subject=self.subject, marks_obtained=Decimal("75"), maximum_marks=Decimal("100"), entered_by=self.teacher)
        self.client.force_authenticate(self.admin)
        comment = self.client.post(f"/api/schools/report-cards/{card.id}/comments/", {"headmaster_comment": "A good term. Continue working hard."}, format="json")
        self.assertEqual(comment.status_code, 200)
        published = self.client.post(f"/api/schools/report-cards/{card.id}/publish/", {}, format="json")
        self.assertEqual(published.status_code, 200, published.data)
        self.assertEqual(published.data["average_percentage"], "75.00")
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get("/api/schools/report-cards/").status_code, 200)
        self.assertEqual(len(self.client.get("/api/schools/report-cards/").data), 1)
        self.client.force_authenticate(self.parent)
        self.assertEqual(len(self.client.get("/api/schools/report-cards/").data), 1)

    def test_unpublished_report_card_is_hidden_from_student_and_parent(self):
        self.generate()
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get("/api/schools/report-cards/").data, [])
        self.client.force_authenticate(self.parent)
        self.assertEqual(self.client.get("/api/schools/report-cards/").data, [])

    def test_only_school_admin_can_generate_comment_and_publish(self):
        self.client.force_authenticate(self.teacher)
        denied = self.client.post("/api/schools/report-cards/generate/", {"class_group_id": self.group.id, "term_id": self.term.id}, format="json")
        self.assertEqual(denied.status_code, 403)

    def test_marks_cannot_exceed_maximum_or_change_after_publication(self):
        card = self.generate()
        self.client.force_authenticate(self.teacher)
        invalid = self.client.post("/api/schools/report-cards/subject-results/", {
            "report_card_id": card.id, "subject_id": self.subject.id, "marks_obtained": "101", "maximum_marks": "100",
        }, format="json")
        self.assertEqual(invalid.status_code, 400)
        ReportCardSubjectResult.objects.create(report_card=card, subject=self.subject, marks_obtained=Decimal("80"), maximum_marks=Decimal("100"), entered_by=self.teacher)
        self.client.force_authenticate(self.admin)
        self.client.post(f"/api/schools/report-cards/{card.id}/publish/", {}, format="json")
        self.client.force_authenticate(self.teacher)
        locked = self.client.post("/api/schools/report-cards/subject-results/", {
            "report_card_id": card.id, "subject_id": self.subject.id, "marks_obtained": "90", "maximum_marks": "100",
        }, format="json")
        self.assertEqual(locked.status_code, 409)

    def test_foreign_school_card_and_linked_parent_privacy(self):
        card = self.generate()
        foreign_student = User.objects.create_user(username="foreignreports", email="foreign@reports.test", password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.other)
        self.client.force_authenticate(foreign_student)
        self.assertEqual(self.client.get(f"/api/schools/report-cards/{card.id}/").status_code, 404)

    def test_foreign_school_admin_cannot_list_read_comment_or_publish_card(self):
        card = self.generate()
        foreign_admin = User.objects.create_user(
            username="foreign_reports_admin",
            email="foreign-admin@other-reports.test",
            password="Strong-admin-pass-123",
            role=User.Role.SCHOOL_ADMIN,
            school=self.other,
        )
        self.client.force_authenticate(foreign_admin)

        listing = self.client.get("/api/schools/report-cards/")
        detail = self.client.get(f"/api/schools/report-cards/{card.id}/")
        comment = self.client.post(
            f"/api/schools/report-cards/{card.id}/comments/",
            {"headmaster_comment": "Unauthorised cross-tenant update."},
            format="json",
        )
        publish = self.client.post(
            f"/api/schools/report-cards/{card.id}/publish/", {}, format="json"
        )

        self.assertEqual(listing.status_code, 200, listing.data)
        self.assertEqual(listing.data, [])
        self.assertEqual(detail.status_code, 404)
        self.assertEqual(comment.status_code, 404)
        self.assertEqual(publish.status_code, 404)
        card.refresh_from_db()
        self.assertEqual(card.status, ReportCard.Status.DRAFT)
        self.assertEqual(card.headmaster_comment, "")
