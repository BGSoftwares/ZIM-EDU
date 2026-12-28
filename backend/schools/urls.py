from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import SchoolRegistrationView, PlatformSchoolListView, PlatformSchoolApprovalView, SchoolMembersView
from .resource_views import LearningResourceListCreateView, LearningResourceReviewView, LearningResourceDownloadView
from .academic_views import (
    TeacherOverviewView, StudentOverviewView, ParentOverviewView,
    AcademicYearViewSet, TermViewSet, CurriculumViewSet, EducationLevelViewSet,
    GradeViewSet, SubjectViewSet, TopicViewSet, LearningObjectiveViewSet,
    ClassGroupViewSet, EnrollmentViewSet, TeacherAllocationViewSet, ParentStudentLinkViewSet,
)

router = DefaultRouter()
router.register("academic-years", AcademicYearViewSet, basename="academic-year")
router.register("terms", TermViewSet, basename="term")
router.register("curricula", CurriculumViewSet, basename="curriculum")
router.register("education-levels", EducationLevelViewSet, basename="education-level")
router.register("grades", GradeViewSet, basename="grade")
router.register("subjects", SubjectViewSet, basename="subject")
router.register("topics", TopicViewSet, basename="topic")
router.register("learning-objectives", LearningObjectiveViewSet, basename="learning-objective")
router.register("classes", ClassGroupViewSet, basename="class-group")
router.register("enrolments", EnrollmentViewSet, basename="enrolment")
router.register("teacher-allocations", TeacherAllocationViewSet, basename="teacher-allocation")
router.register("parent-links", ParentStudentLinkViewSet, basename="parent-link")

urlpatterns = [
    path("register/", SchoolRegistrationView.as_view(), name="school-register"),
    path("platform/", PlatformSchoolListView.as_view(), name="platform-schools"),
    path("platform/<uuid:school_id>/decision/", PlatformSchoolApprovalView.as_view(), name="school-decision"),
    path("members/", SchoolMembersView.as_view(), name="school-members"),
    path("academic/teacher-overview/", TeacherOverviewView.as_view(), name="teacher-overview"),
    path("academic/student-overview/", StudentOverviewView.as_view(), name="student-overview"),
    path("academic/parent-overview/", ParentOverviewView.as_view(), name="parent-overview"),
    path("resources/", LearningResourceListCreateView.as_view(), name="learning-resources"),
    path("resources/<int:resource_id>/review/", LearningResourceReviewView.as_view(), name="learning-resource-review"),
    path("resources/<int:resource_id>/download/", LearningResourceDownloadView.as_view(), name="learning-resource-download"),
    path("academic/", include(router.urls)),
]
