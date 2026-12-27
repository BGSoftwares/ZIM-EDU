from django.urls import path
from .views import SchoolRegistrationView, PlatformSchoolListView, PlatformSchoolApprovalView, SchoolMembersView

urlpatterns = [
    path("register/", SchoolRegistrationView.as_view(), name="school-register"),
    path("platform/", PlatformSchoolListView.as_view(), name="platform-schools"),
    path("platform/<uuid:school_id>/decision/", PlatformSchoolApprovalView.as_view(), name="school-decision"),
    path("members/", SchoolMembersView.as_view(), name="school-members"),
]
