from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.authtoken.models import Token
from .models import AuditEvent
from rest_framework.test import APIClient
from schools.models import School
User = get_user_model()

class UserRoleTests(TestCase):
    def test_new_user_defaults_to_student_role(self):
        user = User.objects.create_user(username="learner01", email="learner@example.test", password="Strong-test-pass-123")
        self.assertEqual(user.role, User.Role.STUDENT)
        self.assertTrue(user.check_password("Strong-test-pass-123"))
    def test_superuser_receives_platform_administrator_role(self):
        user = User.objects.create_superuser(username="platformroot", email="platformroot@example.test", password="Strong-platform-pass-123")
        self.assertEqual(user.role, User.Role.SUPER_ADMIN)

    def test_email_is_unique(self):
        User.objects.create_user(username="learner01", email="learner@example.test", password="Strong-test-pass-123")
        with self.assertRaises(Exception):
            User.objects.create_user(username="learner02", email="learner@example.test", password="Strong-test-pass-123")

class AuthenticationApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Approved Academy", slug="approved-academy", contact_email="office@approved.test", status=School.Status.APPROVED)
        self.user = User.objects.create_user(username="learner01", email="learner@example.test", password="Strong-test-pass-123", school=self.school, role=User.Role.STUDENT)
    def test_login_accepts_email_and_returns_token(self):
        response = self.client.post("/api/auth/login/", {"identifier": "learner@example.test", "password": "Strong-test-pass-123"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["token"])
        self.assertEqual(response.data["user"]["role"], User.Role.STUDENT)
    def test_pending_school_account_is_told_to_wait_for_approval(self):
        self.school.status = School.Status.PENDING
        self.school.save(update_fields=["status"])
        response = self.client.post("/api/auth/login/", {"identifier": "learner@example.test", "password": "Strong-test-pass-123"}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("not yet been approved", str(response.data))

    def test_login_rejects_wrong_password(self):
        response = self.client.post("/api/auth/login/", {"identifier": "learner01", "password": "wrong-password"}, format="json")
        self.assertEqual(response.status_code, 400)
    def test_current_user_requires_authentication(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 401)
        self.client.force_authenticate(self.user)
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(str(response.data["school"]), str(self.school.pk))
    def test_logout_revokes_token(self):
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.post("/api/auth/logout/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Token.objects.filter(user=self.user).exists())
    def test_forced_password_change_blocks_school_api(self):
        self.user.must_change_password = True
        self.user.save(update_fields=["must_change_password"])
        self.client.force_authenticate(self.user)
        response = self.client.get("/api/schools/members/")
        self.assertEqual(response.status_code, 403)

    def test_change_password_rotates_token(self):
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        response = self.client.post("/api/auth/change-password/", {"current_password": "Strong-test-pass-123", "new_password": "Another-Strong-pass-456"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Another-Strong-pass-456"))
        self.assertFalse(Token.objects.filter(key=token.key).exists())
