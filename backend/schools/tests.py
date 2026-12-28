from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from .models import School
from accounts.models import AuditEvent
User = get_user_model()

class SchoolModelTests(TestCase):
    def test_school_defaults_to_pending_approval(self):
        school = School.objects.create(name="Muchengeti Secondary", contact_email="office@example.test")
        self.assertEqual(school.status, School.Status.PENDING)
        self.assertEqual(school.slug, "muchengeti-secondary")

class SchoolOnboardingApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.registration = {
            "school_name": "New Horizon School", "registration_number": "EDU-001",
            "contact_email": "office@horizon.test", "contact_phone": "+263771234567",
            "address": "Masvingo, Zimbabwe", "admin_first_name": "Tariro",
            "admin_last_name": "Moyo", "admin_email": "admin@horizon.test",
            "admin_username": "horizonadmin", "admin_password": "Secure-Horizon-Password-123",
        }
    def test_public_registration_creates_pending_school_and_inactive_admin(self):
        response = self.client.post("/api/schools/register/", self.registration, format="json")
        self.assertEqual(response.status_code, 201)
        school = School.objects.get(name="New Horizon School")
        admin = User.objects.get(username="horizonadmin")
        self.assertEqual(school.status, School.Status.PENDING)
        self.assertEqual(admin.role, User.Role.SCHOOL_ADMIN)
        self.assertFalse(admin.is_active)
        self.assertEqual(admin.school_id, school.id)
        self.assertTrue(AuditEvent.objects.filter(action="school.registration_submitted", school=school).exists())
    def test_platform_admin_can_approve_school_and_activate_members(self):
        self.client.post("/api/schools/register/", self.registration, format="json")
        school = School.objects.get(name="New Horizon School")
        platform_admin = User.objects.create_superuser(username="root", email="root@zimedu.test", password="Strong-admin-pass-123")
        self.client.force_authenticate(platform_admin)
        decision = self.client.post(f"/api/schools/platform/{school.id}/decision/", {"decision": "approve"}, format="json")
        self.assertEqual(decision.status_code, 200)
        school.refresh_from_db()
        admin = User.objects.get(username="horizonadmin")
        self.assertEqual(school.status, School.Status.APPROVED)
        self.assertEqual(school.approved_by_id, platform_admin.id)
        self.assertTrue(admin.is_active)
        self.assertTrue(AuditEvent.objects.filter(action="school.approved", school=school, actor=platform_admin).exists())
    def test_platform_admin_can_reject_school_registration(self):
        self.client.post("/api/schools/register/", self.registration, format="json")
        school = School.objects.get(name="New Horizon School")
        platform_admin = User.objects.create_superuser(username="rootreject", email="rootreject@zimedu.test", password="Strong-admin-pass-123")
        self.client.force_authenticate(platform_admin)
        response = self.client.post(f"/api/schools/platform/{school.id}/decision/", {"decision": "reject"}, format="json")
        self.assertEqual(response.status_code, 200)
        school.refresh_from_db()
        self.assertEqual(school.status, School.Status.REJECTED)
        self.assertFalse(User.objects.get(username="horizonadmin").is_active)

    def test_non_platform_user_cannot_list_all_schools(self):
        user = User.objects.create_user(username="student", email="student@school.test", password="Strong-student-pass-123")
        self.client.force_authenticate(user)
        self.assertEqual(self.client.get("/api/schools/platform/").status_code, 403)

class SchoolTenantIsolationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school_a = School.objects.create(name="School A", slug="school-a", contact_email="a@example.test", status=School.Status.APPROVED)
        self.school_b = School.objects.create(name="School B", slug="school-b", contact_email="b@example.test", status=School.Status.APPROVED)
        self.admin_a = User.objects.create_user(username="admina", email="admina@example.test", password="Strong-admin-pass-123", role=User.Role.SCHOOL_ADMIN, school=self.school_a)
        self.student_a = User.objects.create_user(username="studenta", email="studenta@example.test", password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.school_a)
        self.student_b = User.objects.create_user(username="studentb", email="studentb@example.test", password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.school_b)
    def test_school_admin_sees_only_own_school_members(self):
        self.client.force_authenticate(self.admin_a)
        response = self.client.get("/api/schools/members/")
        self.assertEqual(response.status_code, 200)
        ids = {row["id"] for row in response.data}
        self.assertEqual(ids, {self.admin_a.id, self.student_a.id})
        self.assertNotIn(self.student_b.id, ids)
    def test_school_admin_creates_member_in_own_school_with_forced_password_change(self):
        self.client.force_authenticate(self.admin_a)
        response = self.client.post("/api/schools/members/", {
            "username": "newteacher", "email": "newteacher@example.test",
            "first_name": "New", "last_name": "Teacher", "role": User.Role.TEACHER,
            "password": "Teacher-Temporary-Password-123",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        member = User.objects.get(username="newteacher")
        self.assertEqual(member.school_id, self.school_a.id)
        self.assertEqual(member.role, User.Role.TEACHER)
        self.assertTrue(member.must_change_password)
        self.assertTrue(AuditEvent.objects.filter(action="school.member_created", actor=self.admin_a, target_id=str(member.id)).exists())

    def test_student_cannot_list_school_members(self):
        self.client.force_authenticate(self.student_a)
        self.assertEqual(self.client.get("/api/schools/members/").status_code, 403)


from datetime import date
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from .models import School
from .academic_models import AcademicYear, Curriculum, Subject, ClassGroup, Grade, EducationLevel
from accounts.models import AuditEvent

User = get_user_model()


class AcademicConfigurationApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Academic Test School", slug="academic-test", contact_email="office@academic.test", status=School.Status.APPROVED)
        self.other_school = School.objects.create(name="Other Academic School", slug="other-academic", contact_email="office@other.test", status=School.Status.APPROVED)
        self.admin = User.objects.create_user(username="academicadmin", email="admin@academic.test", password="Strong-admin-pass-123", role=User.Role.SCHOOL_ADMIN, school=self.school)
        self.year = AcademicYear.objects.create(school=self.school, name="2027", start_date=date(2027, 1, 1), end_date=date(2027, 12, 31), is_current=True)
        self.client.force_authenticate(self.admin)

    def test_school_admin_can_create_curriculum_in_own_school(self):
        response = self.client.post("/api/schools/academic/curricula/", {
            "name": "ZIMSEC", "code": "zimsec", "pathway": "zimsec",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["name"], "ZIMSEC")
        self.assertEqual(Curriculum.objects.get(code="zimsec").school_id, self.school.id)

    def test_school_admin_only_lists_own_academic_years(self):
        AcademicYear.objects.create(school=self.other_school, name="2027", start_date=date(2027, 1, 1), end_date=date(2027, 12, 31))
        response = self.client.get("/api/schools/academic/academic-years/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], "2027")

    def test_cross_school_curriculum_reference_is_rejected(self):
        foreign = Curriculum.objects.create(school=self.other_school, name="Foreign", code="foreign")
        response = self.client.post("/api/schools/academic/subjects/", {
            "curriculum": foreign.id, "name": "Mathematics",
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Subject.objects.filter(name="Mathematics").exists())

    def test_non_school_admin_cannot_manage_academic_configuration(self):
        student = User.objects.create_user(username="academicstudent", email="student@academic.test", password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.school)
        self.client.force_authenticate(student)
        response = self.client.post("/api/schools/academic/curricula/", {
            "name": "Blocked", "code": "blocked", "pathway": "zimsec",
        }, format="json")
        self.assertEqual(response.status_code, 403)


class TeacherOverviewApiTests(TestCase):
    def setUp(self):
        from datetime import date
        from .academic_models import AcademicYear, Curriculum, EducationLevel, Grade, Subject, ClassGroup, TeacherAllocation, Enrollment
        self.AcademicYear = AcademicYear
        self.ClassGroup = ClassGroup
        self.TeacherAllocation = TeacherAllocation
        self.Enrollment = Enrollment
        self.client = APIClient()
        self.school = School.objects.create(name="Teacher Overview School", slug="teacher-overview", contact_email="office@teacher.test", status=School.Status.APPROVED)
        self.teacher = User.objects.create_user(username="overviewteacher", email="teacher@teacher.test", password="Strong-teacher-pass-123", role=User.Role.TEACHER, school=self.school)
        self.student = User.objects.create_user(username="overviewstudent", email="learner@teacher.test", password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.school)
        year = AcademicYear.objects.create(school=self.school, name="2027", start_date=date(2027, 1, 1), end_date=date(2027, 12, 31), is_current=True)
        curriculum = Curriculum.objects.create(school=self.school, name="ZIMSEC", code="zimsec", pathway="zimsec")
        level = EducationLevel.objects.create(school=self.school, curriculum=curriculum, name="O Level")
        grade = Grade.objects.create(school=self.school, level=level, name="Form 4")
        subject = Subject.objects.create(school=self.school, curriculum=curriculum, name="Computer Science")
        group = ClassGroup.objects.create(school=self.school, academic_year=year, grade=grade, name="Form 4A")
        TeacherAllocation.objects.create(school=self.school, teacher=self.teacher, class_group=group, subject=subject)
        Enrollment.objects.create(school=self.school, student=self.student, class_group=group, enrolled_on=date(2027, 1, 12))

    def test_teacher_receives_only_assigned_classes_and_active_counts(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.get("/api/schools/academic/teacher-overview/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["assignment_count"], 1)
        self.assertEqual(response.data["assignments"][0]["subject"], "Computer Science")
        self.assertEqual(response.data["assignments"][0]["active_students"], 1)

    def test_non_teacher_cannot_access_teacher_overview(self):
        self.client.force_authenticate(self.student)
        response = self.client.get("/api/schools/academic/teacher-overview/")
        self.assertEqual(response.status_code, 403)


class StudentParentOverviewApiTests(TestCase):
    def setUp(self):
        from datetime import date
        from .academic_models import AcademicYear, Curriculum, EducationLevel, Grade, Subject, ClassGroup, Enrollment, TeacherAllocation, ParentStudentLink
        self.client = APIClient()
        self.school = School.objects.create(name="Family Portal School", slug="family-portal", contact_email="office@family.test", status=School.Status.APPROVED)
        self.student = User.objects.create_user(username="portalstudent", email="student@family.test", password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.school, first_name="Tariro", last_name="Moyo")
        self.parent = User.objects.create_user(username="portalparent", email="parent@family.test", password="Strong-parent-pass-123", role=User.Role.PARENT, school=self.school, first_name="Rudo", last_name="Moyo")
        teacher = User.objects.create_user(username="portalteacher", email="teacher@family.test", password="Strong-teacher-pass-123", role=User.Role.TEACHER, school=self.school, first_name="Tendai", last_name="Dube")
        year = AcademicYear.objects.create(school=self.school, name="2027", start_date=date(2027, 1, 1), end_date=date(2027, 12, 31), is_current=True)
        curriculum = Curriculum.objects.create(school=self.school, name="ZIMSEC", code="zimsec", pathway="zimsec")
        level = EducationLevel.objects.create(school=self.school, curriculum=curriculum, name="O Level")
        grade = Grade.objects.create(school=self.school, level=level, name="Form 4")
        subject = Subject.objects.create(school=self.school, curriculum=curriculum, name="Mathematics")
        group = ClassGroup.objects.create(school=self.school, academic_year=year, grade=grade, name="Form 4B")
        Enrollment.objects.create(school=self.school, student=self.student, class_group=group, enrolled_on=date(2027, 1, 10))
        TeacherAllocation.objects.create(school=self.school, teacher=teacher, class_group=group, subject=subject)
        ParentStudentLink.objects.create(school=self.school, parent=self.parent, student=self.student, relationship="Mother", is_primary_contact=True)

    def test_student_sees_only_own_enrolments_and_assigned_subjects(self):
        self.client.force_authenticate(self.student)
        response = self.client.get("/api/schools/academic/student-overview/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["enrolment_count"], 1)
        self.assertEqual(response.data["enrolments"][0]["subjects"][0]["name"], "Mathematics")

    def test_parent_sees_only_linked_learner(self):
        self.client.force_authenticate(self.parent)
        response = self.client.get("/api/schools/academic/parent-overview/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["child_count"], 1)
        self.assertEqual(response.data["children"][0]["name"], "Tariro Moyo")
        self.assertEqual(response.data["children"][0]["relationship"], "Mother")

    def test_teacher_cannot_access_parent_overview(self):
        teacher = User.objects.get(username="portalteacher")
        self.client.force_authenticate(teacher)
        response = self.client.get("/api/schools/academic/parent-overview/")
        self.assertEqual(response.status_code, 403)


from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from .models import LearningResource
from .academic_models import AcademicYear, Curriculum, EducationLevel, Grade, ClassGroup, Enrollment, ParentStudentLink
from datetime import date
import tempfile


@override_settings(MEDIA_ROOT=tempfile.gettempdir())
class LearningResourceApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Resource School", slug="resource-school", contact_email="office@resource.test", status=School.Status.APPROVED)
        self.other_school = School.objects.create(name="Other Resource School", slug="other-resource-school", contact_email="office@other-resource.test", status=School.Status.APPROVED)
        self.admin = User.objects.create_user(username="resourceadmin", email="admin@resource.test", password="Strong-admin-pass-123", role=User.Role.SCHOOL_ADMIN, school=self.school)
        self.student = User.objects.create_user(username="resourcestudent", email="student@resource.test", password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.school)
        self.parent = User.objects.create_user(username="resourceparent", email="parent@resource.test", password="Strong-parent-pass-123", role=User.Role.PARENT, school=self.school)
        year = AcademicYear.objects.create(school=self.school, name="2028", start_date=date(2028, 1, 1), end_date=date(2028, 12, 31), is_current=True)
        curriculum = Curriculum.objects.create(school=self.school, name="ZIMSEC", code="zimsec")
        level = EducationLevel.objects.create(school=self.school, curriculum=curriculum, name="O Level")
        grade = Grade.objects.create(school=self.school, level=level, name="Form 4")
        self.group = ClassGroup.objects.create(school=self.school, academic_year=year, grade=grade, name="Form 4A")
        Enrollment.objects.create(school=self.school, student=self.student, class_group=self.group, enrolled_on=date(2028, 1, 10))
        ParentStudentLink.objects.create(school=self.school, parent=self.parent, student=self.student, relationship="Guardian")

    def upload(self, client=None, title="Biology notes", **extra):
        client = client or self.client
        payload = {
            "title": title, "description": "Approved revision notes",
            "category": "notes", "class_group": str(self.group.id),
            "file": SimpleUploadedFile("biology-notes.pdf", b"%PDF-1.4 test file", content_type="application/pdf"),
        }
        payload.update(extra)
        return client.post("/api/schools/resources/", payload, format="multipart")

    def test_school_admin_uploads_resource_into_pending_review(self):
        self.client.force_authenticate(self.admin)
        response = self.upload()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], LearningResource.Status.PENDING)
        self.assertEqual(LearningResource.objects.get().school_id, self.school.id)

    def test_student_cannot_upload_resources(self):
        self.client.force_authenticate(self.student)
        self.assertEqual(self.upload().status_code, 403)

    def test_unsupported_file_type_is_rejected(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post("/api/schools/resources/", {
            "title": "Unsafe file", "category": "notes",
            "file": SimpleUploadedFile("payload.exe", b"MZ", content_type="application/octet-stream"),
        }, format="multipart")
        self.assertEqual(response.status_code, 400)

    def test_student_sees_class_resource_only_after_publication(self):
        self.client.force_authenticate(self.admin)
        response = self.upload()
        resource_id = response.data["id"]
        self.client.force_authenticate(self.student)
        self.assertEqual(self.client.get("/api/schools/resources/").data, [])
        self.client.force_authenticate(self.admin)
        self.client.post(f"/api/schools/resources/{resource_id}/review/", {"decision": "publish"}, format="json")
        self.client.force_authenticate(self.student)
        visible = self.client.get("/api/schools/resources/")
        self.assertEqual(len(visible.data), 1)
        self.assertEqual(visible.data[0]["title"], "Biology notes")

    def test_parent_downloads_published_resource_for_linked_child(self):
        self.client.force_authenticate(self.admin)
        response = self.upload()
        resource_id = response.data["id"]
        self.client.post(f"/api/schools/resources/{resource_id}/review/", {"decision": "publish"}, format="json")
        self.client.force_authenticate(self.parent)
        download = self.client.get(f"/api/schools/resources/{resource_id}/download/")
        self.assertEqual(download.status_code, 200)
        self.assertIn("attachment", download["Content-Disposition"])

    def test_other_school_cannot_download_resource(self):
        self.client.force_authenticate(self.admin)
        response = self.upload()
        resource_id = response.data["id"]
        foreign_student = User.objects.create_user(username="foreignresource", email="foreign@other-resource.test", password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.other_school)
        self.client.force_authenticate(foreign_student)
        self.assertEqual(self.client.get(f"/api/schools/resources/{resource_id}/download/").status_code, 404)

    def test_file_extension_with_mismatched_content_is_rejected(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post("/api/schools/resources/", {
            "title": "Fake PDF", "category": "notes",
            "file": SimpleUploadedFile("fake.pdf", b"this is not a PDF", content_type="application/pdf"),
        }, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(LearningResource.objects.exists())


    def test_class_resource_inherits_grade_and_academic_year(self):
        self.client.force_authenticate(self.admin)
        response = self.upload()
        self.assertEqual(response.status_code, 201)
        resource = LearningResource.objects.get(pk=response.data["id"])
        self.assertEqual(resource.grade_id, self.group.grade_id)
        self.assertEqual(resource.academic_year_id, self.group.academic_year_id)

    def test_rejection_requires_a_reason_and_pending_item_cannot_be_republished(self):
        self.client.force_authenticate(self.admin)
        response = self.upload()
        resource_id = response.data["id"]
        missing_note = self.client.post(
            f"/api/schools/resources/{resource_id}/review/",
            {"decision": "reject", "note": "   "}, format="json",
        )
        self.assertEqual(missing_note.status_code, 400)
        rejected = self.client.post(
            f"/api/schools/resources/{resource_id}/review/",
            {"decision": "reject", "note": "Outdated syllabus edition."}, format="json",
        )
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(rejected.data["status"], LearningResource.Status.REJECTED)
        self.assertEqual(rejected.data["review_note"], "Outdated syllabus edition.")
        republish = self.client.post(
            f"/api/schools/resources/{resource_id}/review/",
            {"decision": "publish"}, format="json",
        )
        self.assertEqual(republish.status_code, 409)

    def test_content_manager_can_upload_within_own_school(self):
        manager = User.objects.create_user(
            username="resourcecontentmanager", email="contentmanager@resource.test",
            password="Strong-content-pass-123", role=User.Role.CONTENT_MANAGER,
            school=self.school,
        )
        self.client.force_authenticate(manager)
        response = self.upload()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(LearningResource.objects.get(pk=response.data["id"]).school_id, self.school.id)

    def test_grade_filter_is_applied_and_invalid_id_is_rejected(self):
        self.client.force_authenticate(self.admin)
        self.upload()
        filtered = self.client.get(f"/api/schools/resources/?grade={self.group.grade_id}")
        self.assertEqual(filtered.status_code, 200)
        self.assertEqual(len(filtered.data), 1)
        invalid = self.client.get("/api/schools/resources/?grade=not-a-number")
        self.assertEqual(invalid.status_code, 400)

    def test_subject_from_another_curriculum_is_rejected_for_grade(self):
        self.client.force_authenticate(self.admin)
        other_curriculum = Curriculum.objects.create(
            school=self.school, name="Cambridge", code="cambridge", pathway="cambridge",
        )
        foreign_subject = Subject.objects.create(
            school=self.school, curriculum=other_curriculum, name="Cambridge Biology",
        )
        response = self.upload(subject=str(foreign_subject.id))
        self.assertEqual(response.status_code, 400)
        self.assertIn("subject", response.data)
        self.assertFalse(LearningResource.objects.exists())

    def test_download_count_increments_and_response_is_attachment(self):
        self.client.force_authenticate(self.admin)
        response = self.upload()
        resource = LearningResource.objects.get(pk=response.data["id"])
        self.client.get(f"/api/schools/resources/{resource.id}/download/")
        resource.refresh_from_db()
        self.assertEqual(resource.download_count, 1)
        self.assertEqual(
            self.client.get(f"/api/schools/resources/{resource.id}/download/").get("X-Content-Type-Options"),
            "nosniff",
        )


class ContentManagerAcademicReadOnlyTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(
            name="Content Metadata School", slug="content-metadata",
            contact_email="metadata@content.test", status=School.Status.APPROVED,
        )
        self.manager = User.objects.create_user(
            username="metadata_manager", email="metadata-manager@content.test",
            password="Strong-content-pass-123", role=User.Role.CONTENT_MANAGER,
            school=self.school,
        )
        self.curriculum = Curriculum.objects.create(
            school=self.school, name="ZIMSEC", code="zimsec",
        )

    def test_content_manager_can_read_school_subject_metadata(self):
        Subject.objects.create(
            school=self.school, curriculum=self.curriculum, name="Agriculture",
        )
        self.client.force_authenticate(self.manager)
        response = self.client.get("/api/schools/academic/subjects/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["name"] for item in response.data], ["Agriculture"])

    def test_content_manager_cannot_change_academic_configuration(self):
        self.client.force_authenticate(self.manager)
        response = self.client.post("/api/schools/academic/subjects/", {
            "curriculum": self.curriculum.id, "name": "Unauthorised subject",
        }, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Subject.objects.filter(name="Unauthorised subject").exists())


from .assessment_models import Question, Assessment, AssessmentQuestion, AssessmentAttempt, AssessmentResponse


class AssessmentEngineApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Assessment School", slug="assessment-school", contact_email="office@assessment.test", status=School.Status.APPROVED)
        self.other_school = School.objects.create(name="Other Assessment School", slug="other-assessment-school", contact_email="office@other-assessment.test", status=School.Status.APPROVED)
        self.admin = User.objects.create_user(username="assessmentadmin", email="admin@assessment.test", password="Strong-admin-pass-123", role=User.Role.SCHOOL_ADMIN, school=self.school)
        self.teacher = User.objects.create_user(username="assessmentteacher", email="teacher@assessment.test", password="Strong-teacher-pass-123", role=User.Role.TEACHER, school=self.school)
        self.student = User.objects.create_user(username="assessmentstudent", email="student@assessment.test", password="Strong-student-pass-123", role=User.Role.STUDENT, school=self.school)
        self.parent = User.objects.create_user(username="assessmentparent", email="parent@assessment.test", password="Strong-parent-pass-123", role=User.Role.PARENT, school=self.school)
        self.year = AcademicYear.objects.create(school=self.school, name="2027", start_date=date(2027, 1, 1), end_date=date(2027, 12, 31), is_current=True)
        self.curriculum = Curriculum.objects.create(school=self.school, name="ZIMSEC", code="zimsec", pathway="zimsec")
        self.level = EducationLevel.objects.create(school=self.school, curriculum=self.curriculum, name="O Level")
        self.grade = Grade.objects.create(school=self.school, level=self.level, name="Form 4")
        self.subject = Subject.objects.create(school=self.school, curriculum=self.curriculum, name="Computer Science")
        self.group = ClassGroup.objects.create(school=self.school, academic_year=self.year, grade=self.grade, name="Form 4A")
        from .academic_models import TeacherAllocation, Enrollment, ParentStudentLink
        TeacherAllocation.objects.create(school=self.school, teacher=self.teacher, class_group=self.group, subject=self.subject)
        Enrollment.objects.create(school=self.school, student=self.student, class_group=self.group, enrolled_on=date(2027, 1, 10))
        ParentStudentLink.objects.create(school=self.school, parent=self.parent, student=self.student, relationship="Guardian")

    def make_question(self, question_type="multiple_choice", prompt="Which is binary?"):
        payload = {
            "subject": self.subject.id, "grade": self.grade.id, "question_type": question_type,
            "prompt": prompt, "default_marks": "2",
            "options": [{"id": "a", "label": "Decimal"}, {"id": "b", "label": "Binary"}] if question_type == "multiple_choice" else [],
            "answer_key": "b" if question_type == "multiple_choice" else (True if question_type == "true_false" else "binary"),
        }
        return self.client.post("/api/schools/assessments/questions/", payload, format="json")

    def make_assessment(self, question_id, kind="class_test"):
        return self.client.post("/api/schools/assessments/", {
            "title": "Form 4 Computer Science Test", "kind": kind,
            "subject": self.subject.id, "grade": self.grade.id,
            "class_group": self.group.id, "academic_year": self.year.id,
            "max_attempts": 2, "items": [{"question_id": question_id, "marks": "2"}],
        }, format="json")

    def test_teacher_can_create_questions_only_for_allocated_subject(self):
        self.client.force_authenticate(self.teacher)
        response = self.make_question()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Question.objects.get(pk=response.data["id"]).school_id, self.school.id)
        foreign_subject = Subject.objects.create(school=self.school, curriculum=self.curriculum, name="Agriculture")
        denied = self.client.post("/api/schools/assessments/questions/", {
            "subject": foreign_subject.id, "question_type": "essay", "prompt": "Explain soil erosion.",
        }, format="json")
        self.assertEqual(denied.status_code, 403)

    def test_question_cannot_reference_another_school_subject(self):
        self.client.force_authenticate(self.admin)
        foreign_curriculum = Curriculum.objects.create(school=self.other_school, name="Other", code="other")
        foreign_subject = Subject.objects.create(school=self.other_school, curriculum=foreign_curriculum, name="Foreign")
        response = self.client.post("/api/schools/assessments/questions/", {
            "subject": foreign_subject.id, "question_type": "essay", "prompt": "Explain.",
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_teacher_can_build_and_publish_assessment_for_allocated_class(self):
        self.client.force_authenticate(self.teacher)
        question = self.make_question()
        self.assertEqual(question.status_code, 201)
        assessment = self.make_assessment(question.data["id"])
        self.assertEqual(assessment.status_code, 201)
        self.assertEqual(assessment.data["total_marks"], "2.00")
        published = self.client.post(f"/api/schools/assessments/{assessment.data['id']}/publish/", {}, format="json")
        self.assertEqual(published.status_code, 200)
        self.assertEqual(published.data["status"], Assessment.Status.PUBLISHED)

    def test_teacher_cannot_create_assessment_for_unallocated_class(self):
        self.client.force_authenticate(self.teacher)
        question = self.make_question()
        other_group = ClassGroup.objects.create(school=self.school, academic_year=self.year, grade=self.grade, name="Form 4B")
        response = self.client.post("/api/schools/assessments/", {
            "title": "Unauthorised test", "subject": self.subject.id, "grade": self.grade.id,
            "class_group": other_group.id, "academic_year": self.year.id,
            "items": [{"question_id": question.data["id"]}],
        }, format="json")
        self.assertEqual(response.status_code, 403)

    def test_student_starts_assessment_without_receiving_answer_key_and_auto_marks(self):
        self.client.force_authenticate(self.teacher)
        question = self.make_question()
        assessment = self.make_assessment(question.data["id"])
        self.client.post(f"/api/schools/assessments/{assessment.data['id']}/publish/", {}, format="json")
        self.client.force_authenticate(self.student)
        available = self.client.get("/api/schools/assessments/available/")
        self.assertEqual(available.status_code, 200)
        self.assertEqual(len(available.data), 1)
        started = self.client.post(f"/api/schools/assessments/{assessment.data['id']}/start/", {}, format="json")
        self.assertEqual(started.status_code, 200)
        question_payload = started.data["assessment"]["items"][0]["question"]
        self.assertNotIn("answer_key", question_payload)
        self.assertEqual(question_payload["options"][1]["id"], "b")
        submitted = self.client.post(f"/api/schools/assessments/attempts/{started.data['attempt_id']}/submit/", {
            "responses": [{"assessment_question_id": started.data["assessment"]["items"][0]["id"], "answer": "b"}],
        }, format="json")
        self.assertEqual(submitted.status_code, 200)
        self.assertEqual(submitted.data["status"], AssessmentAttempt.Status.MARKED)
        self.assertEqual(submitted.data["score"], "2.00")

    def test_student_cannot_start_assessment_for_another_class(self):
        self.client.force_authenticate(self.admin)
        question = self.make_question()
        other_group = ClassGroup.objects.create(school=self.school, academic_year=self.year, grade=self.grade, name="Form 4C")
        assessment = self.client.post("/api/schools/assessments/", {
            "title": "Other class test", "subject": self.subject.id, "grade": self.grade.id,
            "class_group": other_group.id, "academic_year": self.year.id,
            "items": [{"question_id": question.data["id"]}],
        }, format="json")
        self.client.post(f"/api/schools/assessments/{assessment.data['id']}/publish/", {}, format="json")
        self.client.force_authenticate(self.student)
        response = self.client.post(f"/api/schools/assessments/{assessment.data['id']}/start/", {}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_essay_requires_teacher_marking_and_parent_can_see_linked_result(self):
        self.client.force_authenticate(self.teacher)
        essay = self.client.post("/api/schools/assessments/questions/", {
            "subject": self.subject.id, "grade": self.grade.id,
            "question_type": "essay", "prompt": "Explain two functions of an operating system.",
            "default_marks": "10",
        }, format="json")
        assessment = self.make_assessment(essay.data["id"])
        self.client.post(f"/api/schools/assessments/{assessment.data['id']}/publish/", {}, format="json")
        self.client.force_authenticate(self.student)
        started = self.client.post(f"/api/schools/assessments/{assessment.data['id']}/start/", {}, format="json")
        question_item = started.data["assessment"]["items"][0]
        submitted = self.client.post(f"/api/schools/assessments/attempts/{started.data['attempt_id']}/submit/", {
            "responses": [{"assessment_question_id": question_item["id"], "answer": "Manages hardware and software resources."}],
        }, format="json")
        self.assertEqual(submitted.data["status"], AssessmentAttempt.Status.SUBMITTED)
        response_row = AssessmentResponse.objects.get(attempt_id=started.data["attempt_id"])
        self.client.force_authenticate(self.teacher)
        marked = self.client.post(f"/api/schools/assessments/attempts/{started.data['attempt_id']}/mark/", {
            "responses": [{"response_id": response_row.id, "awarded_marks": "2", "feedback": "Good explanation."}],
        }, format="json")
        self.assertEqual(marked.status_code, 200)
        self.assertEqual(marked.data["score"], "2.00")
        self.client.force_authenticate(self.parent)
        results = self.client.get("/api/schools/assessments/results/")
        self.assertEqual(results.status_code, 200)
        self.assertEqual(len(results.data), 1)
        self.assertEqual(results.data[0]["score"], "2.00")

    def test_unlinked_parent_cannot_view_student_results(self):
        self.client.force_authenticate(self.parent)
        response = self.client.get("/api/schools/assessments/results/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])


    def test_true_false_string_submission_is_normalized_and_marked(self):
        self.client.force_authenticate(self.teacher)
        question = self.make_question(question_type="true_false", prompt="A computer uses binary data.")
        assessment = self.make_assessment(question.data["id"])
        self.client.post(f"/api/schools/assessments/{assessment.data['id']}/publish/", {}, format="json")
        self.client.force_authenticate(self.student)
        started = self.client.post(f"/api/schools/assessments/{assessment.data['id']}/start/", {}, format="json")
        item_id = started.data["assessment"]["items"][0]["id"]
        submitted = self.client.post(f"/api/schools/assessments/attempts/{started.data['attempt_id']}/submit/", {
            "responses": [{"assessment_question_id": item_id, "answer": "true"}],
        }, format="json")
        self.assertEqual(submitted.status_code, 200)
        self.assertEqual(submitted.data["score"], "2.00")

    def test_expired_attempt_is_closed_by_server(self):
        from datetime import timedelta
        from django.utils import timezone
        self.client.force_authenticate(self.teacher)
        question = self.make_question()
        assessment = self.make_assessment(question.data["id"])
        Assessment.objects.filter(pk=assessment.data["id"]).update(duration_minutes=1)
        self.client.post(f"/api/schools/assessments/{assessment.data['id']}/publish/", {}, format="json")
        self.client.force_authenticate(self.student)
        started = self.client.post(f"/api/schools/assessments/{assessment.data['id']}/start/", {}, format="json")
        AssessmentAttempt.objects.filter(pk=started.data["attempt_id"]).update(
            started_at=timezone.now() - timedelta(minutes=2)
        )
        response = self.client.post(f"/api/schools/assessments/attempts/{started.data['attempt_id']}/submit/", {
            "responses": [],
        }, format="json")
        self.assertEqual(response.status_code, 409)
        attempt = AssessmentAttempt.objects.get(pk=started.data["attempt_id"])
        self.assertEqual(attempt.status, AssessmentAttempt.Status.MARKED)
        self.assertEqual(attempt.score, 0)
