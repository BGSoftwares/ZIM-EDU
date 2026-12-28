from django.urls import path
from .views import (
    LoginView, LogoutView, CurrentUserView, ChangePasswordView,
    PasswordResetRequestView, PasswordResetConfirmView,
    EmailVerificationResendView, EmailVerificationConfirmView,
    MfaChallengeView, MfaStatusView, MfaSetupView, MfaEnableView, MfaDisableView,
)
from .csrf import CsrfTokenView\nfrom .security_views import PlatformSecurityAuditView, PlatformAdminMfaResetView

urlpatterns = [
    path("csrf/", CsrfTokenView.as_view(), name="csrf-token"),
    path("login/", LoginView.as_view(), name="api-login"),
    path("logout/", LogoutView.as_view(), name="api-logout"),
    path("me/", CurrentUserView.as_view(), name="current-user"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
    path("email-verification/resend/", EmailVerificationResendView.as_view(), name="email-verification-resend"),
    path("email-verification/confirm/", EmailVerificationConfirmView.as_view(), name="email-verification-confirm"),
    path("mfa/challenge/", MfaChallengeView.as_view(), name="mfa-challenge"),
    path("mfa/status/", MfaStatusView.as_view(), name="mfa-status"),
    path("mfa/setup/", MfaSetupView.as_view(), name="mfa-setup"),
    path("mfa/enable/", MfaEnableView.as_view(), name="mfa-enable"),
    path("mfa/disable/", MfaDisableView.as_view(), name="mfa-disable"),\n    path("platform/security/audit/", PlatformSecurityAuditView.as_view(), name="platform-security-audit"),\n    path("platform/security/mfa-reset/", PlatformAdminMfaResetView.as_view(), name="platform-admin-mfa-reset"),
    path("password-reset/request/", PasswordResetRequestView.as_view(), name="password-reset-request"),
    path("password-reset/confirm/", PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
]
