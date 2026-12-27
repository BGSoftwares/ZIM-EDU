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
