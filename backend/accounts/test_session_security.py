import time

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from schools.models import School

User = get_user_model()


@override_settings(
    ZIMEDU_SESSION_IDLE_TIMEOUT=60,
    ZIMEDU_SESSION_ABSOLUTE_TIMEOUT=120,
)
class SessionLifecycleTests(TestCase):
    def setUp(self):
        self.school = School.objects.create(
            name="Session Test Academy",
            slug="session-test-academy",
            contact_email="office@session-test.test",
            status=School.Status.APPROVED,
        )
        self.user = User.objects.create_user(
            username="sessionlearner",
            email="sessionlearner@example.test",
            password="Strong-session-pass-123",
            role=User.Role.STUDENT,
            school=self.school,
        )
        self.client = APIClient()
        self.client.force_login(self.user)

    def set_session_times(self, *, started_at, last_activity_at):
        session = self.client.session
        session["_zimedu_session_started_at"] = started_at
        session["_zimedu_last_activity_at"] = last_activity_at
        session.save()

    def test_idle_session_expiry_logs_user_out(self):
        now = int(time.time())
        self.set_session_times(started_at=now - 90, last_activity_at=now - 61)

        response = self.client.get("/api/auth/me/")

        self.assertEqual(response.status_code, 403)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_absolute_session_expiry_applies_even_when_recently_active(self):
        now = int(time.time())
        self.set_session_times(started_at=now - 121, last_activity_at=now - 5)

        response = self.client.get("/api/auth/me/")

        self.assertEqual(response.status_code, 403)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_active_session_refreshes_its_idle_activity_timestamp(self):
        now = int(time.time())
        self.set_session_times(started_at=now - 30, last_activity_at=now - 30)

        response = self.client.get("/api/auth/me/")

        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(
            self.client.session["_zimedu_last_activity_at"],
            now,
        )

    def test_new_authenticated_session_records_lifecycle_timestamps(self):
        response = self.client.get("/api/auth/me/")

        self.assertEqual(response.status_code, 200)
        session = self.client.session
        self.assertIn("_zimedu_session_started_at", session)
        self.assertIn("_zimedu_last_activity_at", session)
