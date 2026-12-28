from django.contrib.auth import login, logout, update_session_auth_hash, get_user_model
from django.core import signing
from django.core.exceptions import ValidationError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import LoginSerializer, ChangePasswordSerializer, UserProfileSerializer
from .audit import record_audit_event
from .email_verification import (
    EMAIL_VERIFICATION_MAX_AGE,
    EMAIL_VERIFICATION_SALT,
    send_verification_email,
)
from .throttles import LoginRateThrottle, PasswordResetRateThrottle

User = get_user_model()


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []
    throttle_classes = [LoginRateThrottle]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        login(request, user)
        request.session.cycle_key()
        record_audit_event(action="auth.login", actor=user, school=user.school, target=user, request=request)
        return Response({"user": UserProfileSerializer(user).data})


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
                f"Hello {user.first_name or user.username},\n\n"
                f"Use the secure link below to reset your ZIM EDU password. "
                f"The link expires after {settings.PASSWORD_RESET_TIMEOUT // 3600} hours.\n\n"
                f"{reset_url}\n\nIf you did not request this change, ignore this email."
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
