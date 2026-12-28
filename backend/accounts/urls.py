from django.urls import path
from .views import (
    LoginView, LogoutView, CurrentUserView, ChangePasswordView,
    PasswordResetRequestView, PasswordResetConfirmView,
    EmailVerificationResendView, EmailVerificationConfirmView,
)
from .csrf import CsrfTokenView

urlpatterns = [
    path("csrf/", CsrfTokenView.as_view(), name="csrf-token"),
    path("login/", LoginView.as_view(), name="api-login"),
    path("logout/", LogoutView.as_view(), name="api-logout"),
    path("me/", CurrentUserView.as_view(), name="current-user"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
    path("email-verification/resend/", EmailVerificationResendView.as_view(), name="email-verification-resend"),
    path("email-verification/confirm/", EmailVerificationConfirmView.as_view(), name="email-verification-confirm"),
    path("password-reset/request/", PasswordResetRequestView.as_view(), name="password-reset-request"),
    path("password-reset/confirm/", PasswordResetConfirmView.as_view(), name="password-reset-confirm"),
]
