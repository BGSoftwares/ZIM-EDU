from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import SchoolRegistrationView, PlatformSchoolListView, PlatformSchoolApprovalView, SchoolMembersView
from .resource_views import LearningResourceListCreateView, LearningResourceReviewView, LearningResourceDownloadView\nfrom .assessment_views import (QuestionBankView, QuestionActivateView, AssessmentListCreateView, AssessmentPublishView, AvailableAssessmentsView, AssessmentStartView, AssessmentSubmitView, AssessmentMarkView, AssessmentResultsView)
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
    path("assessments/questions/", QuestionBankView.as_view(), name="assessment-questions"),\n    path("assessments/questions/<int:question_id>/activate/", QuestionActivateView.as_view(), name="assessment-question-activate"),\n    path("assessments/", AssessmentListCreateView.as_view(), name="assessments"),\n    path("assessments/available/", AvailableAssessmentsView.as_view(), name="available-assessments"),\n    path("assessments/<int:assessment_id>/publish/", AssessmentPublishView.as_view(), name="assessment-publish"),\n    path("assessments/<int:assessment_id>/start/", AssessmentStartView.as_view(), name="assessment-start"),\n    path("assessments/<int:assessment_id>/results/", AssessmentResultsView.as_view(), name="assessment-results"),\n    path("assessments/results/", AssessmentResultsView.as_view(), name="my-assessment-results"),\n    path("assessments/attempts/<int:attempt_id>/submit/", AssessmentSubmitView.as_view(), name="assessment-submit"),\n    path("assessments/attempts/<int:attempt_id>/mark/", AssessmentMarkView.as_view(), name="assessment-mark"),\n    path("resources/", LearningResourceListCreateView.as_view(), name="learning-resources"),
    path("resources/<int:resource_id>/review/", LearningResourceReviewView.as_view(), name="learning-resource-review"),
    path("resources/<int:resource_id>/download/", LearningResourceDownloadView.as_view(), name="learning-resource-download"),
    path("academic/", include(router.urls)),
]
