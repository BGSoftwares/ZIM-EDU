from django.contrib import admin
from .models import School, LearningResource\nfrom .assessment_models import Question, Assessment, AssessmentQuestion, AssessmentAttempt, AssessmentResponse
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
\n\nfor model in (Question, Assessment, AssessmentQuestion, AssessmentAttempt, AssessmentResponse):\n    admin.site.register(model)\n