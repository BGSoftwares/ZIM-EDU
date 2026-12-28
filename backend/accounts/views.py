import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import login, logout, update_session_auth_hash, get_user_model
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.views import APIView

from .serializers import LoginSerializer, ChangePasswordSerializer, UserProfileSerializer
from .audit import record_audit_event
from .email_verification import (
    EMAIL_VERIFICATION_MAX_AGE,
    EMAIL_VERIFICATION_SALT,
    send_verification_email,
)
from .throttles import LoginRateThrottle, PasswordResetRateThrottle, MfaChallengeRateThrottle, MfaRateThrottle
from .mfa import decrypt_totp_secret, encrypt_totp_secret, generate_recovery_codes, verify_recovery_code, verify_totp
from .models import MfaLoginChallenge
import pyotp

User = get_user_model()


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [LoginRateThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        try:
            serializer.is_valid(raise_exception=True)
        except DRFValidationError:
            record_audit_event(action="auth.login_failed", metadata={"failure": "invalid_credentials"}, request=request)
            raise
        user = serializer.validated_data["user"]
        if user.mfa_enabled:
            password_fingerprint = hmac.new(
                settings.SECRET_KEY.encode("utf-8"), user.password.encode("utf-8"), hashlib.sha256
            ).hexdigest()
            logout(request)
            MfaLoginChallenge.objects.filter(expires_at__lt=timezone.now() - timedelta(days=1)).delete()
            challenge_record = MfaLoginChallenge.objects.create(
                user=user,
                token_hash=hashlib.sha256(secrets.token_bytes(32)).hexdigest(),
                expires_at=timezone.now() + timedelta(minutes=5),
            )
            challenge = signing.dumps(
                {"user_id": user.pk, "password_fingerprint": password_fingerprint, "challenge_id": challenge_record.pk},
                salt="zimedu.accounts.mfa-login",
                compress=True,
            )
            challenge_record.token_hash = hashlib.sha256(challenge.encode("utf-8")).hexdigest()
            challenge_record.save(update_fields=["token_hash"])
            return Response({"mfa_required": True, "challenge_token": challenge})
        login(request, user)
        request.session.cycle_key()
        record_audit_event(action="auth.login", actor=user, school=user.school, target=user, request=request)
        return Response({"user": UserProfileSerializer(user).data})



class MfaChallengeView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [MfaChallengeRateThrottle]

    @method_decorator(csrf_protect)
    def post(self, request):
        challenge_token = request.data.get("challenge_token", "")
        code = request.data.get("code", "")
        if not isinstance(challenge_token, str) or not challenge_token:
            return Response({"detail": "The MFA challenge is invalid or expired."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            payload = signing.loads(challenge_token, salt="zimedu.accounts.mfa-login", max_age=300)
            user = User.objects.get(pk=payload.get("user_id"))
        except (signing.BadSignature, signing.SignatureExpired, TypeError, ValueError, OverflowError, User.DoesNotExist, AttributeError):
            return Response({"detail": "The MFA challenge is invalid or expired."}, status=status.HTTP_400_BAD_REQUEST)

        expected_fingerprint = hmac.new(
            settings.SECRET_KEY.encode("utf-8"), user.password.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(payload.get("password_fingerprint", ""), expected_fingerprint):
            return Response({"detail": "The MFA challenge is invalid or expired."}, status=status.HTTP_400_BAD_REQUEST)
        if not user.is_active or not user.email_verified or not user.mfa_enabled:
            return Response({"detail": "The MFA challenge is invalid or expired."}, status=status.HTTP_400_BAD_REQUEST)
        if not (user.is_superuser or user.role == User.Role.SUPER_ADMIN):
            if not user.school or user.school.status != "approved":
                return Response({"detail": "This account or school is not active."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with transaction.atomic():
                challenge_record = MfaLoginChallenge.objects.select_for_update().get(
                    pk=payload.get("challenge_id"),
                    user=user,
                    token_hash=hashlib.sha256(challenge_token.encode("utf-8")).hexdigest(),
                    consumed_at__isnull=True,
                    expires_at__gt=timezone.now(),
                )
                if not verify_totp(user, code) and not verify_recovery_code(user, code):
                    return Response({"detail": "The authenticator code or recovery code is incorrect."}, status=status.HTTP_400_BAD_REQUEST)
                challenge_record.consumed_at = timezone.now()
                challenge_record.save(update_fields=["consumed_at"])
        except MfaLoginChallenge.DoesNotExist:
            return Response({"detail": "The MFA challenge is invalid or expired."}, status=status.HTTP_400_BAD_REQUEST)

        login(request, user)
        request.session.cycle_key()
        record_audit_event(action="auth.login_mfa", actor=user, school=user.school, target=user, request=request)
        return Response({"user": UserProfileSerializer(user).data})


class MfaStatusView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response({
            "enabled": request.user.mfa_enabled,
            "required": bool(getattr(settings, "ZIMEDU_REQUIRE_PLATFORM_ADMIN_MFA", False) and request.user.is_platform_admin),
        })


class MfaSetupView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [MfaRateThrottle]

    def post(self, request):
        user = request.user
        if user.mfa_enabled:
            return Response({"detail": "Multi-factor authentication is already enabled."}, status=status.HTTP_400_BAD_REQUEST)
        secret = pyotp.random_base32()
        user.mfa_pending_secret_encrypted = encrypt_totp_secret(secret)
        user.mfa_pending_secret_created_at = timezone.now()
        user.save(update_fields=["mfa_pending_secret_encrypted", "mfa_pending_secret_created_at"])
        uri = pyotp.TOTP(secret).provisioning_uri(
            name=user.email,
            issuer_name="ZIM EDU",
        )
        return Response({
            "secret": secret,
            "otpauth_uri": uri,
            "detail": "Add this account to your authenticator app, then enter the six-digit code to confirm setup.",
        })


class MfaEnableView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [MfaRateThrottle]

    def post(self, request):
        user = request.user
        if user.mfa_enabled or not user.mfa_pending_secret_encrypted or not user.mfa_pending_secret_created_at:
            return Response({"detail": "Start MFA setup before confirming it."}, status=status.HTTP_400_BAD_REQUEST)
        if user.mfa_pending_secret_created_at < timezone.now() - timedelta(minutes=10):
            user.mfa_pending_secret_encrypted = ""
            user.mfa_pending_secret_created_at = None
            user.save(update_fields=["mfa_pending_secret_encrypted", "mfa_pending_secret_created_at"])
            return Response({"detail": "MFA setup expired. Please start again."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            secret = decrypt_totp_secret(user.mfa_pending_secret_encrypted)
        except (ValueError, TypeError):
            user.mfa_pending_secret_encrypted = ""
            user.mfa_pending_secret_created_at = None
            user.save(update_fields=["mfa_pending_secret_encrypted", "mfa_pending_secret_created_at"])
            return Response({"detail": "MFA setup expired. Please start again."}, status=status.HTTP_400_BAD_REQUEST)
        code = request.data.get("code", "")
        if not isinstance(code, str) or not code.isdigit() or len(code) != 6 or not pyotp.TOTP(secret).verify(code, valid_window=1):
            return Response({"detail": "The authenticator code is incorrect."}, status=status.HTTP_400_BAD_REQUEST)

        recovery_codes, recovery_hashes = generate_recovery_codes()
        user.mfa_secret_encrypted = user.mfa_pending_secret_encrypted
        user.mfa_pending_secret_encrypted = ""
        user.mfa_pending_secret_created_at = None
        user.mfa_recovery_codes = recovery_hashes
        user.mfa_enabled = True
        user.save(update_fields=["mfa_secret_encrypted", "mfa_pending_secret_encrypted", "mfa_pending_secret_created_at", "mfa_recovery_codes", "mfa_enabled"])
        record_audit_event(action="auth.mfa_enabled", actor=user, school=user.school, target=user, request=request)
        return Response({
            "detail": "Multi-factor authentication is now enabled. Save these recovery codes somewhere safe; they are shown only once.",
            "recovery_codes": recovery_codes,
        })


class MfaDisableView(APIView):
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [MfaRateThrottle]

    def post(self, request):
        user = request.user
        password = request.data.get("password", "")
        code = request.data.get("code", "")
        if not user.mfa_enabled:
            return Response({"detail": "Multi-factor authentication is not enabled."}, status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(password, str) or not user.check_password(password):
            return Response({"detail": "Your current password is incorrect."}, status=status.HTTP_400_BAD_REQUEST)
        if not verify_totp(user, code) and not verify_recovery_code(user, code):
            return Response({"detail": "The authenticator code or recovery code is incorrect."}, status=status.HTTP_400_BAD_REQUEST)
        user.mfa_enabled = False
        user.mfa_secret_encrypted = ""
        user.mfa_pending_secret_encrypted = ""
        user.mfa_pending_secret_created_at = None
        user.mfa_recovery_codes = []
        user.save(update_fields=["mfa_enabled", "mfa_secret_encrypted", "mfa_pending_secret_encrypted", "mfa_pending_secret_created_at", "mfa_recovery_codes"])
        record_audit_event(action="auth.mfa_disabled", actor=user, school=user.school, target=user, request=request)
        return Response({"detail": "Multi-factor authentication has been disabled."})


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        record_audit_event(action="auth.logout", actor=request.user, school=request.user.school, target=request.user, request=request)
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)


class CurrentUserView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(UserProfileSerializer(request.user).data)


class ChangePasswordView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.must_change_password = False
        user.save(update_fields=["password", "must_change_password"])
        update_session_auth_hash(request, user)
        record_audit_event(action="auth.password_changed", actor=user, school=user.school, target=user, request=request)
        return Response({"detail": "Password updated successfully.", "user": UserProfileSerializer(user).data})


class EmailVerificationResendView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordResetRateThrottle]

    def post(self, request):
        email = str(request.data.get("email", "")).strip()
        user = User.objects.filter(email__iexact=email).first() if email else None
        if user and not user.email_verified:
            send_verification_email(user)
        return Response({
            "detail": "If the account requires verification, instructions will be sent to its registered email address."
        })


class EmailVerificationConfirmView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordResetRateThrottle]

    def post(self, request):
        token = request.data.get("token", "")
        if not isinstance(token, str) or not token:
            return Response({"detail": "This verification link is invalid or has expired."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            payload = signing.loads(
                token,
                salt=EMAIL_VERIFICATION_SALT,
                max_age=EMAIL_VERIFICATION_MAX_AGE,
            )
            user = User.objects.get(pk=payload.get("user_id"), email__iexact=payload.get("email", ""))
        except (signing.BadSignature, signing.SignatureExpired, TypeError, ValueError, OverflowError, User.DoesNotExist, AttributeError):
            return Response({"detail": "This verification link is invalid or has expired."}, status=status.HTTP_400_BAD_REQUEST)

        if not user.email_verified:
            user.email_verified = True
            user.save(update_fields=["email_verified"])
            record_audit_event(
                action="auth.email_verified",
                actor=user,
                school=user.school,
                target=user,
                request=request,
            )
        return Response({"detail": "Your email address has been verified. You can now sign in when your account and school are active."})


class PasswordResetRequestView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordResetRateThrottle]

    def post(self, request):
        email = str(request.data.get("email", "")).strip()
        users = User.objects.filter(email__iexact=email, is_active=True) if email else User.objects.none()
        for user in users:
            if not (user.is_superuser or user.role == User.Role.SUPER_ADMIN):
                if not user.school or user.school.status != "approved":
                    continue
            from django.conf import settings
            from django.contrib.auth.tokens import default_token_generator
            from django.core.mail import send_mail
            from django.utils.encoding import force_bytes
            from django.utils.http import urlsafe_base64_encode
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            reset_url = f"{settings.FRONTEND_BASE_URL}/#password_reset=1&uid={uid}&token={token}"
            message = (
                f"Hello {user.first_name or user.username},\\n\\n"
                f"Use the secure link below to reset your ZIM EDU password. "
                f"The link expires after {settings.PASSWORD_RESET_TIMEOUT // 3600} hours.\\n\\n"
                f"{reset_url}\\n\\nIf you did not request this change, ignore this email."
            )
            try:
                send_mail("Reset your ZIM EDU password", message, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=False)
            except Exception:
                import logging
                logging.getLogger(__name__).exception("Password reset email delivery failed.")
        return Response({"detail": "If an active account matches that email address, password reset instructions will be sent."})


class PasswordResetConfirmView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [PasswordResetRateThrottle]

    def post(self, request):
        from django.contrib.auth.tokens import default_token_generator
        from django.utils.encoding import force_str
        from django.utils.http import urlsafe_base64_decode
        uid = str(request.data.get("uid", ""))
        token = str(request.data.get("token", ""))
        password = request.data.get("new_password", "")
        if not isinstance(password, str):
            password = ""
        try:
            user_id = force_str(urlsafe_base64_decode(uid))
            user = User.objects.get(pk=user_id, is_active=True)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            user = None
        if not user or not default_token_generator.check_token(user, token):
            return Response({"detail": "This password reset link is invalid or has expired."}, status=status.HTTP_400_BAD_REQUEST)
        try:
            from django.contrib.auth import password_validation
            password_validation.validate_password(password, user)
        except ValidationError as exc:
            return Response({"new_password": list(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        user.set_password(password)
        user.must_change_password = False
        user.save(update_fields=["password", "must_change_password"])
        record_audit_event(action="auth.password_reset", actor=user, school=user.school, target=user, request=request)
        return Response({"detail": "Your password has been reset. You can now sign in with your new password."})
