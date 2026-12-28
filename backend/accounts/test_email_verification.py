from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from schools.models import School

User = get_user_model()


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    FRONTEND_BASE_URL="https://zimedu.example",
)
class EmailVerificationApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.school = School.objects.create(
            name="Verification Academy",
            slug="verification-academy",
            contact_email="office@verification.test",
            status=School.Status.APPROVED,
        )
        self.user = User.objects.create_user(
            username="verifylearner",
            email="verify@learner.test",
            password="Strong-verify-pass-123",
            school=self.school,
            role=User.Role.STUDENT,
            email_verified=False,
        )

    def test_login_rejects_unverified_email_without_creating_session(self):
        response = self.client.post(
            "/api/auth/login/",
            {"identifier": self.user.email, "password": "Strong-verify-pass-123"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("verify your email", str(response.data).lower())
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_resend_request_is_generic_and_sends_verification_link(self):
        response = self.client.post(
            "/api/auth/email-verification/resend/",
            {"email": self.user.email},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("if the account requires verification", response.data["detail"].lower())
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("zimedu.example/#email_verify=1&token=", mail.outbox[0].body)

    def test_valid_token_verifies_email_and_can_be_replayed_safely(self):
        self.client.post(
            "/api/auth/email-verification/resend/",
            {"email": self.user.email},
            format="json",
        )
        verify_url = next(line for line in mail.outbox[0].body.splitlines() if "email_verify=1" in line)
        token = parse_qs(urlparse(verify_url).fragment)["token"][0]
        response = self.client.post(
            "/api/auth/email-verification/confirm/",
            {"token": token},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.email_verified)
        replay = self.client.post(
            "/api/auth/email-verification/confirm/",
            {"token": token},
            format="json",
        )
        self.assertEqual(replay.status_code, 200)

    def test_school_registration_creates_unverified_pending_admin_and_sends_email(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post("/api/schools/register/", {
                "school_name": "New Verified School",
                "contact_email": "office@newverified.test",
                "admin_first_name": "Admin",
                "admin_last_name": "User",
                "admin_email": "admin@newverified.test",
                "admin_username": "newverifiedadmin",
                "admin_password": "Strong-verify-pass-123",
            }, format="json")
        self.assertEqual(response.status_code, 201)
        admin = User.objects.get(username="newverifiedadmin")
        self.assertFalse(admin.email_verified)
        self.assertFalse(admin.is_active)
        self.assertEqual(len(mail.outbox), 1)

    def test_school_member_creation_requires_email_verification(self):
        admin = User.objects.create_user(
            username="schooladminverify", email="schooladmin@verification.test",
            password="Strong-verify-pass-123", school=self.school,
            role=User.Role.SCHOOL_ADMIN,
        )
        self.client.force_authenticate(admin)
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post("/api/schools/members/", {
                "username": "newverifiedteacher", "email": "teacher@verification.test",
                "first_name": "New", "last_name": "Teacher",
                "role": User.Role.TEACHER, "password": "Strong-verify-pass-123",
            }, format="json")
        self.assertEqual(response.status_code, 201)
        member = User.objects.get(username="newverifiedteacher")
        self.assertFalse(member.email_verified)
        self.assertTrue(member.is_active)
        self.assertEqual(len(mail.outbox), 1)

    def test_invalid_token_is_rejected(self):
        response = self.client.post(
            "/api/auth/email-verification/confirm/",
            {"token": "not-a-valid-token"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_verification_does_not_activate_pending_school_account(self):
        pending_school = School.objects.create(
            name="Pending Verification Academy",
            slug="pending-verification-academy",
            contact_email="office@pending.test",
            status=School.Status.PENDING,
        )
        pending_user = User.objects.create_user(
            username="pendingverify",
            email="pending@learner.test",
            password="Strong-verify-pass-123",
            school=pending_school,
            role=User.Role.SCHOOL_ADMIN,
            is_active=False,
            email_verified=False,
        )
        self.client.post(
            "/api/auth/email-verification/resend/",
            {"email": pending_user.email},
            format="json",
        )
        verify_url = next(line for line in mail.outbox[-1].body.splitlines() if "email_verify=1" in line)
        token = parse_qs(urlparse(verify_url).fragment)["token"][0]
        response = self.client.post(
            "/api/auth/email-verification/confirm/",
            {"token": token},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        pending_user.refresh_from_db()
        self.assertTrue(pending_user.email_verified)
        self.assertFalse(pending_user.is_active)
