from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import SchoolRegistrationView, PlatformSchoolListView, PlatformSchoolApprovalView, SchoolMembersView
from .resource_views import LearningResourceListCreateView, LearningResourceReviewView, LearningResourceDownloadView
from .analytics_views import LearningAnalyticsView
from .tutor_views import TutorConversationListView, TutorConversationDetailView, TutorMessageCreateView
from .commercial_views import SubscriptionPlanListCreateView, SchoolSubscriptionView, SchoolInvoiceListCreateView, InvoicePaymentListView, SchoolEntitlementsView, InvoiceReceiptView, EcoCashPaymentInstructionsView, InvoicePaymentVerificationView
from .finance_reporting_views import FinanceReportView, SubscriptionRenewalMonitorView
from .billing_notification_views import BillingNotificationListView, BillingNotificationReadView
from .partnership_views import PartnershipAgreementView, PartnershipAgreementDeactivateView, RevenueAllocationView
from .payout_views import PartnerPayoutView, PartnerPayoutActionView, PartnerFinancialStatementView
from .academic_operations_views import TimetableView, AttendanceView
from .learner_transition_views import LearnerTransitionView
from .accounting_views import SchoolCashbookView, SchoolCashbookExportView
from .report_views import ReportCardListView, ReportCardGenerateView, ReportCardSubjectResultView, ReportCardCommentView, ReportCardPublishView, ReportCardDetailView
from .grading_views import GradingScaleView, AcademicPerformanceAnalyticsView, ReportCardPrintView
from .fee_views import FeeScheduleView, FeeInvoiceView, LearnerFeePaymentView, FeePaymentReviewView, FeeReportView, LearnerFeeReceiptView
from .phase23_views import AssessmentWeightConfigurationView, WeightedAssessmentAggregationView, TranscriptSignatureView
from .phase24_views import LearnerProgressionView
from .assessment_views import (AssessmentQuestionListCreateView, AssessmentListCreateView, AssessmentPublishView, AssessmentAttemptListCreateView, AssessmentResponseView, AssessmentSubmitView, AssessmentMarkView, AssessmentAttemptDetailView, AssessmentResultsView)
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
    path("billing/fees/schedules/", FeeScheduleView.as_view(), name="fee-schedules"),
    path("billing/fees/invoices/", FeeInvoiceView.as_view(), name="learner-fee-invoices"),
    path("billing/fees/invoices/<int:invoice_id>/payments/", LearnerFeePaymentView.as_view(), name="learner-fee-payments"),
    path("billing/fees/invoices/<int:invoice_id>/receipt/", LearnerFeeReceiptView.as_view(), name="learner-fee-receipt"),
    path("billing/fees/payments/pending/", FeePaymentReviewView.as_view(), name="learner-fee-payments-pending"),
    path("billing/fees/payments/<int:payment_id>/review/", FeePaymentReviewView.as_view(), name="learner-fee-payment-review"),
    path("billing/fees/reports/", FeeReportView.as_view(), name="learner-fee-reports"),
    path("billing/entitlements/", SchoolEntitlementsView.as_view(), name="billing-entitlements"),
    path("billing/cashbook/", SchoolCashbookView.as_view(), name="school-cashbook"),
    path("billing/cashbook/export/", SchoolCashbookExportView.as_view(), name="school-cashbook-export"),
    path("billing/partnerships/agreements/", PartnershipAgreementView.as_view(), name="partnership-agreements"),
    path("billing/partnerships/agreements/<int:agreement_id>/deactivate/", PartnershipAgreementDeactivateView.as_view(), name="partnership-agreement-deactivate"),
    path("billing/partnerships/allocations/", RevenueAllocationView.as_view(), name="partnership-allocations"),
    path("billing/partner-payouts/", PartnerPayoutView.as_view(), name="partner-payouts"),
    path("billing/partner-payouts/<int:payout_id>/<str:action>/", PartnerPayoutActionView.as_view(), name="partner-payout-action"),
    path("billing/partner-payouts/statement/", PartnerFinancialStatementView.as_view(), name="partner-financial-statement"),
    path("billing/notifications/", BillingNotificationListView.as_view(), name="billing-notifications"),
    path("billing/notifications/<int:notification_id>/read/", BillingNotificationReadView.as_view(), name="billing-notification-read"),
    path("billing/notifications/", BillingNotificationListView.as_view(), name="billing-notifications"),
    path("billing/notifications/<int:notification_id>/read/", BillingNotificationReadView.as_view(), name="billing-notification-read"),
    path("billing/reports/finance/", FinanceReportView.as_view(), name="billing-finance-report"),
    path("billing/subscriptions/renewal-watch/", SubscriptionRenewalMonitorView.as_view(), name="billing-subscription-renewal-watch"),
    path("billing/ecocash/instructions/", EcoCashPaymentInstructionsView.as_view(), name="ecocash-payment-instructions"),
    path("billing/payments/pending/", InvoicePaymentVerificationView.as_view(), name="billing-payments-pending"),
    path("billing/payments/<int:payment_id>/verify/", InvoicePaymentVerificationView.as_view(), name="billing-payment-verify"),
    path("billing/invoices/<int:invoice_id>/receipt/", InvoiceReceiptView.as_view(), name="invoice-receipt"),
    path("billing/plans/", SubscriptionPlanListCreateView.as_view(), name="billing-plans"),
    path("billing/subscriptions/", SchoolSubscriptionView.as_view(), name="billing-subscriptions"),
    path("billing/invoices/", SchoolInvoiceListCreateView.as_view(), name="billing-invoices"),
    path("billing/invoices/<int:invoice_id>/payments/", InvoicePaymentListView.as_view(), name="invoice-payments"),
    path("register/", SchoolRegistrationView.as_view(), name="school-register"),
    path("platform/", PlatformSchoolListView.as_view(), name="platform-schools"),
    path("platform/<uuid:school_id>/decision/", PlatformSchoolApprovalView.as_view(), name="school-decision"),
    path("members/", SchoolMembersView.as_view(), name="school-members"),
    path("academic/timetable/", TimetableView.as_view(), name="academic-timetable"),
    path("academic/attendance/", AttendanceView.as_view(), name="academic-attendance"),
    path("academic/enrolments/transition/", LearnerTransitionView.as_view(), name="academic-learner-transition"),
    path("academic/enrolments/progression/", LearnerProgressionView.as_view(), name="academic-learner-progression"),
    path("academic/teacher-overview/", TeacherOverviewView.as_view(), name="teacher-overview"),
    path("academic/student-overview/", StudentOverviewView.as_view(), name="student-overview"),
    path("academic/parent-overview/", ParentOverviewView.as_view(), name="parent-overview"),
    path("grading-scales/", GradingScaleView.as_view(), name="grading-scales"),
    path("academic/performance-analytics/", AcademicPerformanceAnalyticsView.as_view(), name="academic-performance-analytics"),
    path("report-cards/", ReportCardListView.as_view(), name="report-cards"),
    path("report-cards/generate/", ReportCardGenerateView.as_view(), name="report-cards-generate"),
    path("report-cards/subject-results/", ReportCardSubjectResultView.as_view(), name="report-card-subject-results"),
    path("report-cards/assessment-weights/", AssessmentWeightConfigurationView.as_view(), name="report-card-assessment-weights"),
    path("report-cards/aggregate-assessments/", WeightedAssessmentAggregationView.as_view(), name="report-card-aggregate-assessments"),
    path("report-cards/<int:report_card_id>/sign/", TranscriptSignatureView.as_view(), name="report-card-sign-transcript"),
    path("report-cards/<int:report_card_id>/signature/", TranscriptSignatureView.as_view(), name="report-card-verify-transcript"),
    path("report-cards/<int:report_card_id>/print/", ReportCardPrintView.as_view(), name="report-card-print"),
    path("report-cards/<int:report_card_id>/comments/", ReportCardCommentView.as_view(), name="report-card-comments"),
    path("report-cards/<int:report_card_id>/publish/", ReportCardPublishView.as_view(), name="report-card-publish"),
    path("report-cards/<int:report_card_id>/", ReportCardDetailView.as_view(), name="report-card-detail"),
    path("assessments/questions/", AssessmentQuestionListCreateView.as_view(), name="assessment-questions"),
    path("assessments/", AssessmentListCreateView.as_view(), name="assessments"),
    path("assessments/results/", AssessmentResultsView.as_view(), name="assessment-results"),
    path("assessments/analytics/", LearningAnalyticsView.as_view(), name="learning-analytics"),
    path("tutor/conversations/", TutorConversationListView.as_view(), name="tutor-conversations"),
    path("tutor/conversations/<int:conversation_id>/", TutorConversationDetailView.as_view(), name="tutor-conversation-detail"),
    path("tutor/conversations/<int:conversation_id>/messages/", TutorMessageCreateView.as_view(), name="tutor-messages"),
    path("assessments/<int:assessment_id>/publish/", AssessmentPublishView.as_view(), name="assessment-publish"),
    path("assessments/<int:assessment_id>/attempts/", AssessmentAttemptListCreateView.as_view(), name="assessment-attempts"),
    path("assessments/attempts/<int:attempt_id>/", AssessmentAttemptDetailView.as_view(), name="assessment-attempt-detail"),
    path("assessments/attempts/<int:attempt_id>/responses/", AssessmentResponseView.as_view(), name="assessment-response"),
    path("assessments/attempts/<int:attempt_id>/submit/", AssessmentSubmitView.as_view(), name="assessment-submit"),
    path("assessments/attempts/<int:attempt_id>/mark/", AssessmentMarkView.as_view(), name="assessment-mark"),
    path("resources/", LearningResourceListCreateView.as_view(), name="learning-resources"),
    path("resources/<int:resource_id>/review/", LearningResourceReviewView.as_view(), name="learning-resource-review"),
    path("resources/<int:resource_id>/download/", LearningResourceDownloadView.as_view(), name="learning-resource-download"),
    path("academic/", include(router.urls)),
]
