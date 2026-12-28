from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import AuditEvent

User = get_user_model()


class PlatformSecurityGovernanceTests(TestCase):
    def setUp(self):
        cache.clear()
        self.primary = User.objects.create_superuser(
            username="primary-root", email="root@example.test", password="Strong-root-pass-123"
        )
        self.admin = User.objects.create_user(
            username="platform-admin", email="admin@example.test", password="Strong-admin-pass-123",
            role=User.Role.SUPER_ADMIN, mfa_enabled=True,
            mfa_secret_encrypted="encrypted-value", mfa_recovery_codes=["hashed-code"],
        )
        self.client = APIClient()

    def tearDown(self):
        cache.clear()

    def test_security_audit_requires_platform_admin(self):
        response = self.client.get("/api/auth/platform/security/audit/")
        self.assertEqual(response.status_code, 403)
        self.client.force_login(self.primary)
        response = self.client.get("/api/auth/platform/security/audit/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("events", response.data)
        self.assertIn("suspicious_sources", response.data)

    def test_only_primary_superuser_can_reset_another_admin_mfa(self):
        self.client.force_login(self.admin)
        denied = self.client.post("/api/auth/platform/security/mfa-reset/", {
            "username": self.admin.username, "reason": "Authenticator device was replaced.",
        }, format="json")
        self.assertEqual(denied.status_code, 403)

        self.client.force_login(self.primary)
        response = self.client.post("/api/auth/platform/security/mfa-reset/", {
            "username": self.admin.username, "reason": "Authenticator device was replaced after verification.",
        }, format="json")
        self.assertEqual(response.status_code, 200)
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.mfa_enabled)
        self.assertEqual(self.admin.mfa_secret_encrypted, "")
        self.assertEqual(self.admin.mfa_recovery_codes, [])
        event = AuditEvent.objects.get(action="auth.mfa_admin_reset", target_id=str(self.admin.pk))
        self.assertEqual(event.actor_id, self.primary.pk)
        self.assertIn("reason", event.metadata)

    def test_reset_rejects_self_reset_and_short_reason(self):
        self.client.force_login(self.primary)
        response = self.client.post("/api/auth/platform/security/mfa-reset/", {
            "username": self.primary.username, "reason": "Self reset",
        }, format="json")
        self.assertEqual(response.status_code, 400)

    @override_settings(ZIMEDU_REQUIRE_PLATFORM_ADMIN_MFA=True)
    def test_default_permission_blocks_platform_admin_without_mfa(self):
        from accounts.permissions import IsAuthenticatedAndPasswordChanged
        from rest_framework.test import APIRequestFactory, force_authenticate
        user = User.objects.create_user(
            username="unenrolled-admin", email="unenrolled@example.test",
            password="Strong-admin-pass-456", role=User.Role.SUPER_ADMIN,
        )
        request = APIRequestFactory().get("/api/protected/")
        force_authenticate(request, user=user)
        request.user = user
        self.assertFalse(IsAuthenticatedAndPasswordChanged().has_permission(request, None))
        user.mfa_enabled = True
        user.save(update_fields=["mfa_enabled"])
        request = APIRequestFactory().get("/api/protected/")
        force_authenticate(request, user=user)
        request.user = user
        self.assertTrue(IsAuthenticatedAndPasswordChanged().has_permission(request, None))

    def test_failed_signins_are_audited_and_flagged(self):
        for _ in range(5):
            response = self.client.post("/api/auth/login/", {
                "identifier": "nobody@example.test", "password": "incorrect",
            }, format="json")
            self.assertEqual(response.status_code, 400)
        self.client.force_login(self.primary)
        report = self.client.get("/api/auth/platform/security/audit/")
        self.assertEqual(report.status_code, 200)
        self.assertTrue(any(item["ip_address"] == "127.0.0.1" and item["failed_attempts_15m"] >= 5
                            for item in report.data["suspicious_sources"]))
        failed = AuditEvent.objects.filter(action="auth.login_failed")
        self.assertEqual(failed.count(), 5)
        self.assertTrue(all(event.metadata == {"failure": "invalid_credentials"} for event in failed))
