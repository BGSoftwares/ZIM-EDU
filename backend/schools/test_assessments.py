from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from .models import School
from .academic_models import AcademicYear, Curriculum, EducationLevel, Grade, Subject, ClassGroup, Enrollment, TeacherAllocation, ParentStudentLink
from .assessment_models import Assessment, AssessmentAttempt, AssessmentQuestion


class AssessmentApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(
            name="Assessment School", slug="assessment-school",
            contact_email="office@assessment.test", status=School.Status.APPROVED,
        )
        self.other_school = School.objects.create(
            name="Other Assessment School", slug="other-assessment-school",
            contact_email="office@other-assessment.test", status=School.Status.APPROVED,
        )
        self.admin = User.objects.create_user(
            username="assessmentadmin", email="admin@assessment.test",
            password="Strong-admin-pass-123", role=User.Role.SCHOOL_ADMIN, school=self.school,
        )
        self.teacher = User.objects.create_user(
            username="assessmentteacher", email="teacher@assessment.test",
            password="Strong-teacher-pass-123", role=User.Role.TEACHER, school=self.school,
        )
        self.student = User.objects.create_user(
            username="assessmentstudent", email="student@assessment.test",
            password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.school,
        )
        self.parent = User.objects.create_user(
            username="assessmentparent", email="parent@assessment.test",
            password="Strong-parent-pass-123", role=User.Role.PARENT, school=self.school,
        )
        year = AcademicYear.objects.create(
            school=self.school, name="2027", start_date=date(2027, 1, 1),
            end_date=date(2027, 12, 31), is_current=True,
        )
        curriculum = Curriculum.objects.create(school=self.school, name="ZIMSEC", code="zimsec")
        level = EducationLevel.objects.create(school=self.school, curriculum=curriculum, name="O Level")
        self.grade = Grade.objects.create(school=self.school, level=level, name="Form 4")
        self.subject = Subject.objects.create(school=self.school, curriculum=curriculum, name="Mathematics")
        self.group = ClassGroup.objects.create(
            school=self.school, academic_year=year, grade=self.grade, name="Form 4A",
        )
        self.year = year
        TeacherAllocation.objects.create(
            school=self.school, teacher=self.teacher, class_group=self.group, subject=self.subject,
        )
        Enrollment.objects.create(
            school=self.school, student=self.student, class_group=self.group, enrolled_on=date(2027, 1, 10),
        )
        ParentStudentLink.objects.create(
            school=self.school, parent=self.parent, student=self.student, relationship="Guardian",
        )
        self.mcq = AssessmentQuestion.objects.create(
            school=self.school, subject=self.subject, created_by=self.teacher,
            question_type=AssessmentQuestion.Type.MULTIPLE_CHOICE,
            prompt="What is 2 + 2?", options=["3", "4", "5"], correct_option="1",
            answer_key="Four", default_marks=2,
        )

    def create_assessment(self, question_ids=None):
        self.client.force_authenticate(self.teacher)
        response = self.client.post("/api/schools/assessments/", {
            "title": "Form 4 Mathematics Test", "assessment_type": "test",
            "subject": self.subject.id, "grade": self.grade.id,
            "class_group": self.group.id, "academic_year": self.year.id,
            "duration_minutes": 45, "question_ids": question_ids or [self.mcq.id],
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data["id"]

    def publish(self, assessment_id):
        response = self.client.post(f"/api/schools/assessments/{assessment_id}/publish/", {}, format="json")
        self.assertEqual(response.status_code, 200, response.data)

    def test_teacher_creates_and_publishes_assessment_for_allocated_class(self):
        assessment_id = self.create_assessment()
        self.publish(assessment_id)
        assessment = Assessment.objects.get(id=assessment_id)
        self.assertEqual(assessment.status, Assessment.Status.PUBLISHED)
        self.assertEqual(assessment.items.count(), 1)

    def test_teacher_cannot_create_assessment_for_unallocated_class(self):
        other_group = ClassGroup.objects.create(
            school=self.school, academic_year=self.year, grade=self.grade, name="Form 4B",
        )
        self.client.force_authenticate(self.teacher)
        response = self.client.post("/api/schools/assessments/", {
            "title": "Unauthorised test", "subject": self.subject.id,
            "grade": self.grade.id, "class_group": other_group.id,
            "academic_year": self.year.id, "question_ids": [self.mcq.id],
        }, format="json")
        self.assertEqual(response.status_code, 403)

    def test_question_bank_rejects_foreign_school_subject(self):
        foreign_curriculum = Curriculum.objects.create(
            school=self.other_school, name="Other curriculum", code="other",
        )
        foreign_subject = Subject.objects.create(
            school=self.other_school, curriculum=foreign_curriculum, name="Physics",
        )
        self.client.force_authenticate(self.teacher)
        response = self.client.post("/api/schools/assessments/questions/", {
            "subject": foreign_subject.id, "question_type": "mcq",
            "prompt": "Foreign question", "options": ["A", "B"], "correct_option": "0",
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_student_can_attempt_and_auto_mark_without_answer_key_leakage(self):
        assessment_id = self.create_assessment()
        self.publish(assessment_id)
        self.client.force_authenticate(self.student)
        listing = self.client.get("/api/schools/assessments/")
        self.assertEqual(listing.status_code, 200)
        self.assertEqual(len(listing.data), 1)
        self.assertNotIn("correct_option", listing.data[0]["questions"][0]["question"])
        self.assertNotIn("answer_key", listing.data[0]["questions"][0]["question"])

        started = self.client.post(f"/api/schools/assessments/{assessment_id}/attempts/", {}, format="json")
        self.assertEqual(started.status_code, 201, started.data)
        attempt_id = started.data["id"]
        item_id = started.data["assessment"]["questions"][0]["id"]
        saved = self.client.post(
            f"/api/schools/assessments/attempts/{attempt_id}/responses/",
            {"item_id": item_id, "selected_option": "1"}, format="json",
        )
        self.assertEqual(saved.status_code, 200, saved.data)
        resumed = self.client.post(f"/api/schools/assessments/{assessment_id}/attempts/", {}, format="json")
        self.assertEqual(resumed.status_code, 200, resumed.data)
        self.assertEqual(resumed.data["responses"][0]["selected_option"], "1")
        submitted = self.client.post(f"/api/schools/assessments/attempts/{attempt_id}/submit/", {}, format="json")
        self.assertEqual(submitted.status_code, 200, submitted.data)
        self.assertEqual(submitted.data["status"], AssessmentAttempt.Status.MARKED)
        self.assertEqual(submitted.data["score"], Decimal("2"))

    def test_written_response_requires_teacher_marking_before_final_result(self):
        essay = AssessmentQuestion.objects.create(
            school=self.school, subject=self.subject, created_by=self.teacher,
            question_type=AssessmentQuestion.Type.ESSAY, prompt="Explain your method.",
            answer_key="Award marks for clear working.", default_marks=5,
        )
        assessment_id = self.create_assessment([essay.id])
        self.publish(assessment_id)
        self.client.force_authenticate(self.student)
        started = self.client.post(f"/api/schools/assessments/{assessment_id}/attempts/", {}, format="json")
        attempt_id = started.data["id"]
        item_id = started.data["assessment"]["questions"][0]["id"]
        self.client.post(
            f"/api/schools/assessments/attempts/{attempt_id}/responses/",
            {"item_id": item_id, "answer_text": "I used the stated method."}, format="json",
        )
        submitted = self.client.post(f"/api/schools/assessments/attempts/{attempt_id}/submit/", {}, format="json")
        self.assertEqual(submitted.data["status"], AssessmentAttempt.Status.SUBMITTED)
        self.assertIsNone(submitted.data["score"])

        detail = self.client.get(f"/api/schools/assessments/attempts/{attempt_id}/")
        response_id = detail.data["responses"][0]["id"]
        self.client.force_authenticate(self.teacher)
        marked = self.client.post(
            f"/api/schools/assessments/attempts/{attempt_id}/mark/",
            {"responses": [{"response_id": response_id, "awarded_marks": "4", "feedback": "Good working."}]},
            format="json",
        )
        self.assertEqual(marked.status_code, 200, marked.data)
        self.assertEqual(marked.data["status"], AssessmentAttempt.Status.MARKED)
        self.assertEqual(marked.data["score"], Decimal("4"))

    def test_parent_results_only_include_linked_learner(self):
        assessment_id = self.create_assessment()
        self.publish(assessment_id)
        self.client.force_authenticate(self.student)
        self.client.post(f"/api/schools/assessments/{assessment_id}/attempts/", {}, format="json")
        self.client.force_authenticate(self.parent)
        results = self.client.get("/api/schools/assessments/results/")
        self.assertEqual(results.status_code, 200)
        self.assertEqual(len(results.data), 1)
        self.assertEqual(results.data[0]["student"], "assessmentstudent")

    def test_student_cannot_access_assessment_from_another_school(self):
        assessment_id = self.create_assessment()
        self.publish(assessment_id)
        foreign_student = User.objects.create_user(
            username="foreignassessmentstudent", email="foreign@student.test",
            password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.other_school,
        )
        self.client.force_authenticate(foreign_student)
        response = self.client.post(f"/api/schools/assessments/{assessment_id}/attempts/", {}, format="json")
        self.assertEqual(response.status_code, 404)

    def test_analytics_are_scoped_and_calculate_pass_rates_for_each_role(self):
        assessment_id = self.create_assessment()
        self.publish(assessment_id)
        self.client.force_authenticate(self.student)
        started = self.client.post(f"/api/schools/assessments/{assessment_id}/attempts/", {}, format="json")
        attempt_id = started.data["id"]
        item_id = started.data["assessment"]["questions"][0]["id"]
        saved = self.client.post(
            f"/api/schools/assessments/attempts/{attempt_id}/responses/",
            {"item_id": item_id, "selected_option": "1"}, format="json",
        )
        self.assertEqual(saved.status_code, 200, saved.data)
        submitted = self.client.post(f"/api/schools/assessments/attempts/{attempt_id}/submit/", {}, format="json")
        self.assertEqual(submitted.status_code, 200, submitted.data)

        self.client.force_authenticate(self.teacher)
        teacher_data = self.client.get("/api/schools/assessments/analytics/")
        self.assertEqual(teacher_data.status_code, 200, teacher_data.data)
        self.assertEqual(teacher_data.data["summary"]["attempts"], 1)
        self.assertEqual(teacher_data.data["summary"]["pass_rate"], "100.00")
        self.assertEqual(teacher_data.data["subjects"][0]["name"], "Mathematics")
        self.assertEqual(teacher_data.data["learners"][0]["student_id"], self.student.id)

        self.client.force_authenticate(self.student)
        student_data = self.client.get("/api/schools/assessments/analytics/")
        self.assertEqual(student_data.status_code, 200, student_data.data)
        self.assertEqual(student_data.data["summary"]["average_percentage"], "100.00")
        self.assertEqual(student_data.data["learners"], [])

        self.client.force_authenticate(self.parent)
        parent_data = self.client.get("/api/schools/assessments/analytics/")
        self.assertEqual(parent_data.status_code, 200, parent_data.data)
        self.assertEqual(parent_data.data["summary"]["attempts"], 1)
        self.assertEqual(parent_data.data["recent_results"][0]["student_id"], self.student.id)

        foreign_student = User.objects.create_user(
            username="analyticsforeign", email="analyticsforeign@student.test",
            password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.other_school,
        )
        self.client.force_authenticate(foreign_student)
        foreign_data = self.client.get("/api/schools/assessments/analytics/")
        self.assertEqual(foreign_data.status_code, 200, foreign_data.data)
        self.assertEqual(foreign_data.data["summary"]["attempts"], 0)

    def test_analytics_reject_invalid_filters_and_hide_unallocated_classes(self):
        self.client.force_authenticate(self.teacher)
        invalid = self.client.get("/api/schools/assessments/analytics/?class_group=not-a-number")
        self.assertEqual(invalid.status_code, 400)
        foreign_class = ClassGroup.objects.create(
            school=self.school, academic_year=self.year, grade=self.grade, name="Unallocated Form 4",
        )
        filtered = self.client.get(f"/api/schools/assessments/analytics/?class_group={foreign_class.id}")
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(filtered.data["summary"]["attempts"], 0)

    def test_foreign_school_admin_cannot_list_read_or_publish_assessment(self):
        assessment_id = self.create_assessment()
        foreign_admin = User.objects.create_user(
            username="foreign_assessment_admin",
            email="foreign-admin@other-assessment.test",
            password="Strong-admin-pass-123",
            role=User.Role.SCHOOL_ADMIN,
            school=self.other_school,
        )
        self.client.force_authenticate(foreign_admin)

        listing = self.client.get("/api/schools/assessments/")
        detail = self.client.get(f"/api/schools/assessments/{assessment_id}/")
        publish = self.client.post(
            f"/api/schools/assessments/{assessment_id}/publish/", {}, format="json"
        )

        self.assertEqual(listing.status_code, 200, listing.data)
        self.assertEqual(listing.data, [])
        self.assertEqual(detail.status_code, 404)
        self.assertEqual(publish.status_code, 404)
        self.assertEqual(
            Assessment.objects.get(pk=assessment_id).status,
            Assessment.Status.DRAFT,
        )

    def test_foreign_school_admin_cannot_read_or_list_assessment_attempts(self):
        assessment_id = self.create_assessment()
        self.publish(assessment_id)
        self.client.force_authenticate(self.student)
        started = self.client.post(
            f"/api/schools/assessments/{assessment_id}/attempts/", {}, format="json"
        )
        self.assertEqual(started.status_code, 201, started.data)

        foreign_admin = User.objects.create_user(
            username="foreign_attempt_admin",
            email="foreign-attempt-admin@other-assessment.test",
            password="Strong-admin-pass-123",
            role=User.Role.SCHOOL_ADMIN,
            school=self.other_school,
        )
        self.client.force_authenticate(foreign_admin)
        attempts = self.client.get(
            f"/api/schools/assessments/{assessment_id}/attempts/"
        )
        self.assertEqual(attempts.status_code, 404)
