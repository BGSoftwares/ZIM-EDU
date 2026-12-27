from django.contrib import admin
from .models import School

@admin.register(School)
class SchoolAdmin(admin.ModelAdmin):
    list_display = ("name", "contact_email", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "contact_email", "registration_number")
    readonly_fields = ("created_at", "updated_at", "approved_at")
