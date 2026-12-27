from django.urls import path
from .views import LoginView, LogoutView, CurrentUserView, ChangePasswordView\nfrom .csrf import CsrfTokenView

urlpatterns = [\n    path("csrf/", CsrfTokenView.as_view(), name="csrf-token"),
    path("login/", LoginView.as_view(), name="api-login"),
    path("logout/", LogoutView.as_view(), name="api-logout"),
    path("me/", CurrentUserView.as_view(), name="current-user"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
]
