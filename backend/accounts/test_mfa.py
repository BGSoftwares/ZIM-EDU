import pyotp
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.mfa import decrypt_totp_secret, encrypt_totp_secret
from schools.models import School

User = get_user_model()


@override_settings(DEFAULT_THROTTLE_RATES={"anon": "100/hour", "user": "1000/hour", "login": "10/hour", "school_registration": "5/hour", "password_reset": "5/hour", "mfa": "10/hour", "mfa_challenge": "10/hour", "tutor_chat": "30/hour"})
class MfaApiTests(TestCase):
    def setUp(self):
        self.school = School.objects.create(
            name="MFA Test Academy",
            slug="mfa-test-academy",
            contact_email="office@mfa-test.test",
            status=School.Status.APPROVED,
        )
        self.user = User.objects.create_user(
            username="mfauser", email="mfauser@example.test",
            password="Strong-mfa-pass-123", role=User.Role.STUDENT,
            school=self.school,
        )
        self.client = APIClient()

    def login(self):
        return self.client.post("/api/auth/login/", {
            "identifier": self.user.email, "password": "Strong-mfa-pass-123",
        }, format="json")

    def test_totp_secret_is_encrypted_at_rest(self):
        encrypted = encrypt_totp_secret("JBSWY3DPEHPK3PXP")
        self.assertNotEqual(encrypted, "JBSWY3DPEHPK3PXP")
        self.assertEqual(decrypt_totp_secret(encrypted), "JBSWY3DPEHPK3PXP")

    def test_login_requires_second_factor_when_enabled(self):
        secret = pyotp.random_base32()
        self.user.mfa_enabled = True
        self.user.mfa_secret_encrypted = encrypt_totp_secret(secret)
        self.user.save(update_fields=["mfa_enabled", "mfa_secret_encrypted"])
        response = self.login()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["mfa_required"])
        self.assertIn("challenge_token", response.data)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_totp_challenge_completes_login(self):
        secret = pyotp.random_base32()
        self.user.mfa_enabled = True
        self.user.mfa_secret_encrypted = encrypt_totp_secret(secret)
        self.user.save(update_fields=["mfa_enabled", "mfa_secret_encrypted"])
        challenge = self.login().data["challenge_token"]
        response = self.client.post("/api/auth/mfa/challenge/", {
            "challenge_token": challenge, "code": pyotp.TOTP(secret).now(),
        }, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["user"]["username"], self.user.username)
        self.assertIn("_auth_user_id", self.client.session)

    def test_recovery_code_is_single_use(self):
        from django.contrib.auth.hashers import make_password
        self.user.mfa_enabled = True
        self.user.mfa_secret_encrypted = encrypt_totp_secret(pyotp.random_base32())
        self.user.mfa_recovery_codes = [make_password("AB12CD34EF")]
        self.user.save(update_fields=["mfa_enabled", "mfa_secret_encrypted", "mfa_recovery_codes"])
        challenge = self.login().data["challenge_token"]
        first = self.client.post("/api/auth/mfa/challenge/", {
            "challenge_token": challenge, "code": "AB12CD34EF",
        }, format="json")
        self.assertEqual(first.status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.mfa_recovery_codes, [])
        replay = self.client.post("/api/auth/mfa/challenge/", {
            "challenge_token": challenge, "code": "AB12CD34EF",
        }, format="json")
        self.assertEqual(replay.status_code, 400)

    def test_setup_requires_authenticated_user_and_confirm_enables_mfa(self):
        self.assertEqual(self.client.post("/api/auth/mfa/setup/", {}, format="json").status_code, 403)
        self.client.force_login(self.user)
        setup = self.client.post("/api/auth/mfa/setup/", {}, format="json")
        self.assertEqual(setup.status_code, 200)
        secret = setup.data["secret"]
        confirm = self.client.post("/api/auth/mfa/enable/", {
            "code": pyotp.TOTP(secret).now(),
        }, format="json")
        self.assertEqual(confirm.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.mfa_enabled)
        self.assertEqual(len(confirm.data["recovery_codes"]), 10)
        self.assertNotIn("mfa_secret_encrypted", confirm.data)

    def test_disable_requires_password_and_second_factor(self):
        secret = pyotp.random_base32()
        self.user.mfa_enabled = True
        self.user.mfa_secret_encrypted = encrypt_totp_secret(secret)
        self.user.save(update_fields=["mfa_enabled", "mfa_secret_encrypted"])
        self.client.force_login(self.user)
        denied = self.client.post("/api/auth/mfa/disable/", {
            "password": "wrong-password", "code": pyotp.TOTP(secret).now(),
        }, format="json")
        self.assertEqual(denied.status_code, 400)
        allowed = self.client.post("/api/auth/mfa/disable/", {
            "password": "Strong-mfa-pass-123", "code": pyotp.TOTP(secret).now(),
        }, format="json")
        self.assertEqual(allowed.status_code, 200)
        self.user.refresh_from_db()
        self.assertFalse(self.user.mfa_enabled)
        self.assertEqual(self.user.mfa_secret_encrypted, "")

    def test_pending_enrollment_secret_expires_after_ten_minutes(self):
        from datetime import timedelta
        from django.utils import timezone
        self.client.force_login(self.user)
        setup = self.client.post("/api/auth/mfa/setup/", {}, format="json")
        self.assertEqual(setup.status_code, 200)
        self.user.refresh_from_db()
        self.user.mfa_pending_secret_created_at = timezone.now() - timedelta(minutes=11)
        self.user.save(update_fields=["mfa_pending_secret_created_at"])
        expired = self.client.post("/api/auth/mfa/enable/", {
            "code": pyotp.TOTP(setup.data["secret"]).now(),
        }, format="json")
        self.assertEqual(expired.status_code, 400)
        self.user.refresh_from_db()
        self.assertFalse(self.user.mfa_enabled)
        self.assertEqual(self.user.mfa_pending_secret_encrypted, "")

    def test_password_change_invalidates_existing_mfa_challenge(self):
        secret = pyotp.random_base32()
        self.user.mfa_enabled = True
        self.user.mfa_secret_encrypted = encrypt_totp_secret(secret)
        self.user.save(update_fields=["mfa_enabled", "mfa_secret_encrypted"])
        challenge = self.login().data["challenge_token"]
        self.user.set_password("New-Strong-mfa-pass-456")
        self.user.save(update_fields=["password"])
        response = self.client.post("/api/auth/mfa/challenge/", {
            "challenge_token": challenge, "code": pyotp.TOTP(secret).now(),
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_invalid_challenge_is_rejected(self):
        response = self.client.post("/api/auth/mfa/challenge/", {
            "challenge_token": "invalid", "code": "123456",
        }, format="json")
        self.assertEqual(response.status_code, 400)
