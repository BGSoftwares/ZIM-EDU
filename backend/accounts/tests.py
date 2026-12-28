from django.contrib.auth import get_user_model
from django.test import TestCase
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
        self.client = APIClient(enforce_csrf_checks=True)
        self.school = School.objects.create(name="Approved Academy", slug="approved-academy", contact_email="office@approved.test", status=School.Status.APPROVED)
        self.user = User.objects.create_user(username="learner01", email="learner@example.test", password="Strong-test-pass-123", school=self.school, role=User.Role.STUDENT)

    def csrf_headers(self):
        response = self.client.get("/api/auth/csrf/")
        self.assertEqual(response.status_code, 200)
        return {"HTTP_X_CSRFTOKEN": response.json()["csrfToken"]}

    def login(self):
        return self.client.post(
            "/api/auth/login/",
            {"identifier": "learner@example.test", "password": "Strong-test-pass-123"},
            format="json",
            **self.csrf_headers(),
        )

    def test_csrf_bootstrap_returns_token_and_sets_cookie(self):
        response = self.client.get("/api/auth/csrf/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["csrfToken"])
        self.assertIn("csrftoken", response.cookies)

    def test_login_accepts_email_and_creates_http_session(self):
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("token", response.data)
        self.assertEqual(response.data["user"]["role"], User.Role.STUDENT)
        self.assertIn("sessionid", response.cookies)
        self.assertTrue(self.client.session.get("_auth_user_id"))

    def test_login_rejects_missing_csrf_header(self):
        response = self.client.post(
            "/api/auth/login/",
            {"identifier": "learner@example.test", "password": "Strong-test-pass-123"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_pending_school_account_is_told_to_wait_for_approval(self):
        self.school.status = School.Status.PENDING
        self.school.save(update_fields=["status"])
        response = self.login()
        self.assertEqual(response.status_code, 400)
        self.assertIn("not yet been approved", str(response.data))

    def test_login_rejects_wrong_password(self):
        self.client.get("/api/auth/csrf/")
        response = self.client.post(
            "/api/auth/login/",
            {"identifier": "learner01", "password": "wrong-password"},
            format="json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 400)

    def test_current_user_requires_authentication_and_reads_session(self):
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 403)
        self.assertEqual(self.login().status_code, 200)
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(str(response.data["school"]), str(self.school.pk))

    def test_logout_clears_session(self):
        self.assertEqual(self.login().status_code, 200)
        response = self.client.post("/api/auth/logout/", {}, format="json", **self.csrf_headers())
        self.assertEqual(response.status_code, 204)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_forced_password_change_blocks_school_api(self):
        self.user.must_change_password = True
        self.user.save(update_fields=["must_change_password"])
        self.client.force_authenticate(self.user)
        response = self.client.get("/api/schools/members/")
        self.assertEqual(response.status_code, 403)

    def test_change_password_updates_password_and_preserves_first_login_session(self):
        self.user.must_change_password = True
        self.user.save(update_fields=["must_change_password"])
        self.assertEqual(self.login().status_code, 200)
        response = self.client.post(
            "/api/auth/change-password/",
            {"current_password": "Strong-test-pass-123", "new_password": "Another-Strong-pass-456"},
            format="json",
            **self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("token", response.data)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Another-Strong-pass-456"))
        self.assertEqual(self.client.get("/api/auth/me/").status_code, 200)


from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from urllib.parse import parse_qs, urlparse


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_BASE_URL="https://zimedu.example",
)
class PasswordResetApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.school = School.objects.create(name="Reset Academy", slug="reset-academy", contact_email="office@reset.test", status=School.Status.APPROVED)
        self.user = User.objects.create_user(username="resetlearner", email="reset@learner.test", password="Strong-reset-pass-123", school=self.school, role=User.Role.STUDENT)

    def test_reset_request_sends_link_without_disclosing_account_existence(self):
        valid = self.client.post("/api/auth/password-reset/request/", {"email": self.user.email}, format="json")
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid.data, {"detail": "If an active account matches that email address, password reset instructions will be sent."})
        self.assertEqual(len(mail.outbox), 1)
        unknown = self.client.post("/api/auth/password-reset/request/", {"email": "missing@learner.test"}, format="json")
        self.assertEqual(unknown.status_code, 200)
        self.assertEqual(unknown.data, valid.data)
        self.assertEqual(len(mail.outbox), 1)

    def test_valid_reset_link_changes_password_and_cannot_be_reused(self):
        self.client.post("/api/auth/password-reset/request/", {"email": self.user.email}, format="json")
        reset_url = next(line for line in mail.outbox[0].body.splitlines() if "password_reset=1" in line)
        query = parse_qs(urlparse(reset_url).fragment)
        payload = {"uid": query["uid"][0], "token": query["token"][0], "new_password": "Another-Reset-Pass-456"}
        response = self.client.post("/api/auth/password-reset/confirm/", payload, format="json")
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(payload["new_password"]))
        self.assertFalse(self.user.must_change_password)
        replay = self.client.post("/api/auth/password-reset/confirm/", payload, format="json")
        self.assertEqual(replay.status_code, 400)

    def test_invalid_reset_token_is_rejected(self):
        response = self.client.post("/api/auth/password-reset/confirm/", {
            "uid": "invalid", "token": "invalid", "new_password": "Another-Reset-Pass-456",
        }, format="json")
        self.assertEqual(response.status_code, 400)
