from datetime import date

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from schools.models import School
from schools.academic_models import AcademicYear, Curriculum, EducationLevel, Grade, ClassGroup, Enrollment


class LearnerTransitionApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Transition School", slug="transition-school", contact_email="office@transition.test", status=School.Status.APPROVED)
        self.other = School.objects.create(name="Other Transition School", slug="other-transition-school", contact_email="office@other-transition.test", status=School.Status.APPROVED)
        self.admin = User.objects.create_user(username="transitionadmin", email="admin@transition.test", password="Strong-pass-12345", role=User.Role.SCHOOL_ADMIN, school=self.school)
        self.teacher = User.objects.create_user(username="transitionteacher", email="teacher@transition.test", password="Strong-pass-12345", role=User.Role.TEACHER, school=self.school)
        self.student1 = User.objects.create_user(username="transitionstudent1", email="student1@transition.test", password="Strong-pass-12345", role=User.Role.STUDENT, school=self.school)
        self.student2 = User.objects.create_user(username="transitionstudent2", email="student2@transition.test", password="Strong-pass-12345", role=User.Role.STUDENT, school=self.school)
        self.year1 = AcademicYear.objects.create(school=self.school, name="2027", start_date=date(2027,1,1), end_date=date(2027,12,31), is_current=True)
        self.year2 = AcademicYear.objects.create(school=self.school, name="2028", start_date=date(2028,1,1), end_date=date(2028,12,31))
        self.curriculum = Curriculum.objects.create(school=self.school, name="ZIMSEC", code="zimsec")
        self.level = EducationLevel.objects.create(school=self.school, curriculum=self.curriculum, name="Secondary", sequence=2)
        self.grade4 = Grade.objects.create(school=self.school, level=self.level, name="Form 4", sequence=4)
        self.grade5 = Grade.objects.create(school=self.school, level=self.level, name="Form 5", sequence=5)
        self.source = ClassGroup.objects.create(school=self.school, academic_year=self.year1, grade=self.grade4, name="Form 4A", capacity=10)
        self.next_class = ClassGroup.objects.create(school=self.school, academic_year=self.year2, grade=self.grade5, name="Form 5A", capacity=10)
        self.transfer_class = ClassGroup.objects.create(school=self.school, academic_year=self.year1, grade=self.grade4, name="Form 4B", capacity=10)
        self.enrol1 = Enrollment.objects.create(school=self.school, student=self.student1, class_group=self.source, enrolled_on=date(2027,1,10))
        self.enrol2 = Enrollment.objects.create(school=self.school, student=self.student2, class_group=self.source, enrolled_on=date(2027,1,10))
        self.client.force_authenticate(self.admin)

    def payload(self, **overrides):
        data = {"action":"promote","source_class":self.source.id,"target_class":self.next_class.id,
                "effective_on":"2028-01-10","learner_ids":[self.student1.id,self.student2.id]}
        data.update(overrides)
        return data

    def test_school_admin_can_promote_batch_and_preserve_history(self):
        response = self.client.post("/api/schools/academic/enrolments/transition/", self.payload(), format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 2)
        self.assertEqual(Enrollment.objects.filter(class_group=self.source, status=Enrollment.Status.COMPLETED).count(), 2)
        self.assertEqual(Enrollment.objects.filter(class_group=self.next_class, status=Enrollment.Status.ACTIVE).count(), 2)

    def test_transfer_withdraws_source_enrolment_and_creates_target(self):
        response = self.client.post("/api/schools/academic/enrolments/transition/", self.payload(
            action="transfer", target_class=self.transfer_class.id, effective_on="2027-06-01"), format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Enrollment.objects.filter(class_group=self.source, status=Enrollment.Status.WITHDRAWN).count(), 2)
        self.assertEqual(Enrollment.objects.filter(class_group=self.transfer_class, status=Enrollment.Status.ACTIVE).count(), 2)

    def test_teacher_cannot_transition_learners(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.post("/api/schools/academic/enrolments/transition/", self.payload(), format="json")
        self.assertEqual(response.status_code, 403)

    def test_non_active_or_foreign_learner_invalidates_entire_batch(self):
        response = self.client.post("/api/schools/academic/enrolments/transition/", self.payload(learner_ids=[self.student1.id, 999999]), format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Enrollment.objects.filter(class_group=self.next_class).count(), 0)

    def test_duplicate_learner_ids_are_rejected(self):
        response = self.client.post("/api/schools/academic/enrolments/transition/", self.payload(learner_ids=[self.student1.id,self.student1.id]), format="json")
        self.assertEqual(response.status_code, 400)

    def test_transfer_cannot_cross_academic_years(self):
        response = self.client.post("/api/schools/academic/enrolments/transition/", self.payload(action="transfer"), format="json")
        self.assertEqual(response.status_code, 400)

    def test_promotion_requires_later_year_and_higher_grade(self):
        response = self.client.post("/api/schools/academic/enrolments/transition/", self.payload(target_class=self.transfer_class.id, effective_on="2027-06-01"), format="json")
        self.assertEqual(response.status_code, 400)

    def test_target_capacity_is_checked_before_any_change(self):
        self.next_class.capacity = 1
        self.next_class.save(update_fields=["capacity"])
        response = self.client.post("/api/schools/academic/enrolments/transition/", self.payload(), format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(Enrollment.objects.filter(class_group=self.source, status=Enrollment.Status.ACTIVE).count(), 2)
        self.assertEqual(Enrollment.objects.filter(class_group=self.next_class).count(), 0)

    def test_foreign_school_class_is_not_accessible(self):
        foreign_year = AcademicYear.objects.create(school=self.other, name="2028", start_date=date(2028,1,1), end_date=date(2028,12,31))
        foreign_curriculum = Curriculum.objects.create(school=self.other, name="Other", code="other")
        foreign_level = EducationLevel.objects.create(school=self.other, curriculum=foreign_curriculum, name="Secondary")
        foreign_grade = Grade.objects.create(school=self.other, level=foreign_level, name="Form 5")
        foreign_class = ClassGroup.objects.create(school=self.other, academic_year=foreign_year, grade=foreign_grade, name="Foreign Form 5")
        response = self.client.post("/api/schools/academic/enrolments/transition/", self.payload(target_class=foreign_class.id), format="json")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Enrollment.objects.filter(class_group=self.source, status=Enrollment.Status.ACTIVE).count(), 2)

    def test_school_admin_can_load_only_own_active_roster(self):
        response = self.client.get(f"/api/schools/academic/enrolments/transition/?class_group={self.source.id}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual({row["student_id"] for row in response.data["learners"]}, {self.student1.id, self.student2.id})
