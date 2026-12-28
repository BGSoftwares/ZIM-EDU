from django.contrib import admin
from .models import School, LearningResource
from .academic_models import (
    AcademicYear, Term, Curriculum, EducationLevel, Grade, Subject, Topic,
    LearningObjective, ClassGroup, Enrollment, TeacherAllocation, ParentStudentLink,
)


@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ("name", "contact_email", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "contact_email", "registration_number")
    readonly_fields = ("created_at", "updated_at", "approved_at")


for model in (
    AcademicYear, Term, Curriculum, EducationLevel, Grade, Subject, Topic,
    LearningObjective, ClassGroup, Enrollment, TeacherAllocation, ParentStudentLink,
):
    admin.site.register(model)


@admin.register(LearningResource)
class LearningResourceAdmin(admin.ModelAdmin):
    list_display = ("title", "school", "category", "status", "uploaded_by", "created_at")
    list_filter = ("status", "category", "school")
    search_fields = ("title", "description", "original_filename", "school__name")
    readonly_fields = ("file_size", "content_type", "download_count", "created_at", "updated_at", "reviewed_at")

from . import commercial_admin  # noqa: F401

from .academic_operations_models import TimetableEntry, AttendanceSession, AttendanceRecord


@admin.register(TimetableEntry)
class TimetableEntryAdmin(admin.ModelAdmin):
    list_display = ("school", "class_group", "weekday", "start_time", "end_time", "subject", "teacher")
    list_filter = ("school", "weekday")
    search_fields = ("school__name", "class_group__name", "subject__name", "teacher__username")
    readonly_fields = tuple(field.name for field in TimetableEntry._meta.fields)


@admin.register(AttendanceSession)
class AttendanceSessionAdmin(admin.ModelAdmin):
    list_display = ("school", "class_group", "session_date", "period_label", "marked_by")
    list_filter = ("school", "session_date")
    search_fields = ("school__name", "class_group__name", "marked_by__username")
    readonly_fields = tuple(field.name for field in AttendanceSession._meta.fields)


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ("school", "enrollment", "status", "marked_by", "updated_at")
    list_filter = ("school", "status")
    search_fields = ("school__name", "enrollment__student__username", "enrollment__student__last_name")
    readonly_fields = tuple(field.name for field in AttendanceRecord._meta.fields)


from .report_models import ReportCard, ReportCardSubjectResult


@admin.register(ReportCard)
class ReportCardAdmin(admin.ModelAdmin):
    list_display = ("student", "class_group", "term", "status", "published_at")
    list_filter = ("school", "status", "term")
    search_fields = ("student__username", "student__first_name", "student__last_name", "class_group__name")
    readonly_fields = tuple(field.name for field in ReportCard._meta.fields)


@admin.register(ReportCardSubjectResult)
class ReportCardSubjectResultAdmin(admin.ModelAdmin):
    list_display = ("report_card", "subject", "marks_obtained", "maximum_marks", "entered_by")
    list_filter = ("report_card__school", "subject")
    readonly_fields = tuple(field.name for field in ReportCardSubjectResult._meta.fields)

from .grading_models import GradingScale, GradingBand


class GradingBandInline(admin.TabularInline):
    model = GradingBand
    extra = 0


@admin.register(GradingScale)
class GradingScaleAdmin(admin.ModelAdmin):
    list_display = ("name", "school", "is_default", "created_at")
    list_filter = ("school", "is_default")
    search_fields = ("name", "school__name")
    inlines = [GradingBandInline]

from .fee_models import FeeSchedule, FeeScheduleItem, LearnerFeeInvoice, LearnerFeeInvoiceItem, LearnerFeePayment


class FeeScheduleItemInline(admin.TabularInline):
    model = FeeScheduleItem
    extra = 0


@admin.register(FeeSchedule)
class FeeScheduleAdmin(admin.ModelAdmin):
    list_display = ("name", "school", "class_group", "term", "currency", "is_active")
    list_filter = ("school", "term", "is_active", "currency")
    search_fields = ("name", "class_group__name", "school__name")
    inlines = [FeeScheduleItemInline]
    readonly_fields = ("created_at",)


@admin.register(LearnerFeeInvoice)
class LearnerFeeInvoiceAdmin(admin.ModelAdmin):
    list_display = ("number", "school", "student", "class_group", "term", "total", "currency", "status")
    list_filter = ("school", "status", "term", "currency")
    search_fields = ("number", "student__username", "student__last_name")
    readonly_fields = tuple(field.name for field in LearnerFeeInvoice._meta.fields)


@admin.register(LearnerFeePayment)
class LearnerFeePaymentAdmin(admin.ModelAdmin):
    list_display = ("invoice", "provider", "provider_reference", "amount", "currency", "status", "reviewed_by")
    list_filter = ("status", "provider", "currency", "invoice__school")
    search_fields = ("provider_reference", "invoice__number", "invoice__student__username")
    readonly_fields = tuple(field.name for field in LearnerFeePayment._meta.fields)


from .phase23_models import ReportCardAssessmentWeight, ReportCardTranscriptSignature


@admin.register(ReportCardAssessmentWeight)
class ReportCardAssessmentWeightAdmin(admin.ModelAdmin):
    list_display = ("school", "class_group", "term", "subject", "assessment_type", "weight_percentage")
    list_filter = ("school", "term", "assessment_type")
    readonly_fields = tuple(field.name for field in ReportCardAssessmentWeight._meta.fields)


@admin.register(ReportCardTranscriptSignature)
class ReportCardTranscriptSignatureAdmin(admin.ModelAdmin):
    list_display = ("report_card", "signed_by", "signed_at", "algorithm")
    list_filter = ("algorithm", "signed_at")
    search_fields = ("report_card__student__username", "report_card__student__last_name")
    readonly_fields = tuple(field.name for field in ReportCardTranscriptSignature._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
