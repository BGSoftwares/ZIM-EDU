from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from schools.academic_models import AcademicYear, ClassGroup, Curriculum, EducationLevel, Enrollment, Grade
from schools.models import School
from schools.phase24_models import LearnerProgressionDecision


class LearnerProgressionApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(
            name="Progression School", slug="progression-school",
            contact_email="office@progression.test", status=School.Status.APPROVED,
        )
        self.admin = User.objects.create_user(
            username="progressionadmin", email="admin@progression.test",
            password="Strong-pass-12345", role=User.Role.SCHOOL_ADMIN, school=self.school,
        )
        self.student = User.objects.create_user(
            username="progressionstudent", email="student@progression.test",
            password="Strong-pass-12345", role=User.Role.STUDENT, school=self.school,
        )
        self.year1 = AcademicYear.objects.create(
            school=self.school, name="2027", start_date=date(2027, 1, 1),
            end_date=date(2027, 12, 31), is_current=True,
        )
        self.year2 = AcademicYear.objects.create(
            school=self.school, name="2028", start_date=date(2028, 1, 1),
            end_date=date(2028, 12, 31),
        )
        self.curriculum = Curriculum.objects.create(school=self.school, name="ZIMSEC", code="zimsec")
        self.level = EducationLevel.objects.create(
            school=self.school, curriculum=self.curriculum, name="Secondary", sequence=2,
        )
        self.grade4 = Grade.objects.create(school=self.school, level=self.level, name="Form 4", sequence=4)
        self.grade5 = Grade.objects.create(school=self.school, level=self.level, name="Form 5", sequence=5)
        self.source = ClassGroup.objects.create(
            school=self.school, academic_year=self.year1, grade=self.grade4, name="Form 4A", capacity=10,
        )
        self.repeat_target = ClassGroup.objects.create(
            school=self.school, academic_year=self.year2, grade=self.grade4, name="Form 4B", capacity=10,
        )
        self.graduation_class = ClassGroup.objects.create(
            school=self.school, academic_year=self.year1, grade=self.grade5, name="Form 5A", capacity=10,
        )
        self.enrollment = Enrollment.objects.create(
            school=self.school, student=self.student, class_group=self.source, enrolled_on=date(2027, 1, 10),
        )
        self.client.force_authenticate(self.admin)

    def payload(self, **overrides):
        data = {
            "decision": "repeat", "source_class": self.source.id, "target_class": self.repeat_target.id,
            "effective_on": "2028-01-10", "learner_ids": [self.student.id],
            "reason": "Academic support plan",
        }
        data.update(overrides)
        return data

    def test_repeat_year_creates_next_year_enrolment_and_preserves_decision(self):
        response = self.client.post("/api/schools/academic/enrolments/progression/", self.payload(), format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Enrollment.objects.get(pk=self.enrollment.id).status, Enrollment.Status.COMPLETED)
        self.assertTrue(Enrollment.objects.filter(
            student=self.student, class_group=self.repeat_target, status=Enrollment.Status.ACTIVE,
        ).exists())
        decision = LearnerProgressionDecision.objects.get(source_enrollment=self.enrollment)
        self.assertEqual(decision.decision, LearnerProgressionDecision.Decision.REPEAT)
        self.assertEqual(decision.reason, "Academic support plan")

    def test_graduation_requires_highest_configured_grade(self):
        response = self.client.post("/api/schools/academic/enrolments/progression/", self.payload(
            decision="graduate", target_class=None, effective_on="2027-11-30",
        ), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Enrollment.objects.get(pk=self.enrollment.id).status, Enrollment.Status.ACTIVE)

    def test_highest_grade_can_be_graduated_without_target_class(self):
        final_enrollment = Enrollment.objects.create(
            school=self.school, student=self.student, class_group=self.graduation_class,
            enrolled_on=date(2027, 1, 10),
        )
        response = self.client.post("/api/schools/academic/enrolments/progression/", {
            "decision": "graduate", "source_class": self.graduation_class.id,
            "effective_on": "2027-11-30", "learner_ids": [self.student.id],
        }, format="json")
        self.assertEqual(response.status_code, 200)
        final_enrollment.refresh_from_db()
        self.assertEqual(final_enrollment.status, Enrollment.Status.COMPLETED)
        self.assertEqual(
            LearnerProgressionDecision.objects.get(source_enrollment=final_enrollment).decision,
            LearnerProgressionDecision.Decision.GRADUATE,
        )

    def test_non_admin_cannot_record_progression_decisions(self):
        teacher = User.objects.create_user(
            username="progressionteacher", email="teacher@progression.test",
            password="Strong-pass-12345", role=User.Role.TEACHER, school=self.school,
        )
        self.client.force_authenticate(teacher)
        response = self.client.post("/api/schools/academic/enrolments/progression/", self.payload(), format="json")
        self.assertEqual(response.status_code, 403)

    def test_duplicate_decision_is_rejected_without_changing_history(self):
        self.client.post("/api/schools/academic/enrolments/progression/", self.payload(), format="json")
        response = self.client.post("/api/schools/academic/enrolments/progression/", self.payload(), format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(LearnerProgressionDecision.objects.filter(source_enrollment=self.enrollment).count(), 1)


    def test_foreign_school_classes_cannot_be_used_for_progression(self):
        other_school = School.objects.create(
            name="Other Progression School", slug="other-progression-school",
            contact_email="other@progression.test", status=School.Status.APPROVED,
        )
        foreign_admin = User.objects.create_user(
            username="foreignprogressionadmin", email="foreignadmin@progression.test",
            password="Strong-pass-12345", role=User.Role.SCHOOL_ADMIN, school=other_school,
        )
        foreign_year = AcademicYear.objects.create(
            school=other_school, name="2028", start_date=date(2028, 1, 1),
            end_date=date(2028, 12, 31), is_current=True,
        )
        foreign_curriculum = Curriculum.objects.create(
            school=other_school, name="Other Curriculum", code="other-curriculum",
        )
        foreign_level = EducationLevel.objects.create(
            school=other_school, curriculum=foreign_curriculum, name="Secondary", sequence=2,
        )
        foreign_grade = Grade.objects.create(
            school=other_school, level=foreign_level, name="Form 4", sequence=4,
        )
        foreign_class = ClassGroup.objects.create(
            school=other_school, academic_year=foreign_year, grade=foreign_grade,
            name="Foreign Form 4A", capacity=10,
        )
        foreign_enrollment = Enrollment.objects.create(
            school=other_school, student=User.objects.create_user(
                username="foreignprogressionstudent", email="foreignstudent@progression.test",
                password="Strong-pass-12345", role=User.Role.STUDENT, school=other_school,
            ), class_group=foreign_class, enrolled_on=date(2028, 1, 10),
        )

        self.client.force_authenticate(self.admin)
        roster = self.client.get(
            f"/api/schools/academic/enrolments/progression/?class_group={foreign_class.id}"
        )
        self.assertEqual(roster.status_code, 404)

        foreign_source = self.client.post(
            "/api/schools/academic/enrolments/progression/",
            self.payload(source_class=foreign_class.id),
            format="json",
        )
        self.assertEqual(foreign_source.status_code, 404)

        foreign_target = self.client.post(
            "/api/schools/academic/enrolments/progression/",
            self.payload(target_class=foreign_class.id),
            format="json",
        )
        self.assertEqual(foreign_target.status_code, 404)
        self.assertEqual(
            Enrollment.objects.get(pk=self.enrollment.pk).status,
            Enrollment.Status.ACTIVE,
        )
        self.assertEqual(
            Enrollment.objects.get(pk=foreign_enrollment.pk).status,
            Enrollment.Status.ACTIVE,
        )
        self.assertFalse(LearnerProgressionDecision.objects.exists())
        self.assertFalse(
            Enrollment.objects.filter(student=self.student, class_group=foreign_class).exists()
        )
