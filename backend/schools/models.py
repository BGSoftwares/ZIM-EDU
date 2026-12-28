import uuid
from django.conf import settings
from django.db import models
from django.utils.text import slugify

class School(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending approval"
        APPROVED = "approved", "Approved"
        SUSPENDED = "suspended", "Suspended"
        REJECTED = "rejected", "Rejected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True)
    registration_number = models.CharField(max_length=80, blank=True)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=32, blank=True)
    address = models.TextField(blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="approved_schools")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


# Keep academic models in this app's model registry for migrations and admin discovery.
from .academic_models import (AcademicYear, Term, Curriculum, EducationLevel, Grade, Subject, Topic, LearningObjective, ClassGroup, Enrollment, TeacherAllocation, ParentStudentLink)  # noqa: E402,F401
from .resource_models import LearningResource  # noqa: E402,F401
from .assessment_models import AssessmentQuestion, Assessment, AssessmentItem, AssessmentAttempt, AssessmentResponse  # noqa: E402,F401
from .tutor_models import TutorConversation, TutorKnowledgeChunk, TutorMessage, TutorMessageSource  # noqa: E402,F401
from .commercial_models import SubscriptionPlan, SchoolSubscription, SchoolInvoice, PaymentRecord, BillingNotification  # noqa: E402,F401
from .partnership_models import PartnershipAgreement, RevenueAllocation  # noqa: E402,F401
from .payout_models import PartnerPayout, PartnerPayoutEvent  # noqa: E402,F401
from .academic_operations_models import TimetableEntry, AttendanceSession, AttendanceRecord  # noqa: E402,F401
from .accounting_models import SchoolCashbookEntry  # noqa: E402,F401
from .report_models import ReportCard, ReportCardSubjectResult  # noqa: E402,F401
from .grading_models import GradingScale, GradingBand  # noqa: E402,F401
from .fee_models import FeeSchedule, FeeScheduleItem, LearnerFeeInvoice, LearnerFeeInvoiceItem, LearnerFeePayment  # noqa: E402,F401
from .phase23_models import ReportCardAssessmentWeight, ReportCardTranscriptSignature  # noqa: E402,F401
from .phase24_models import LearnerProgressionDecision  # noqa: E402,F401
