from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import AuditEvent, User

@admin.register(User)
class ZimEduUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("ZIM EDU access", {"fields": ("role", "school", "phone_number", "must_change_password")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("ZIM EDU access", {"fields": ("email", "role", "school", "phone_number")}),
    )
    list_display = ("username", "email", "first_name", "last_name", "role", "school", "is_active")
    list_filter = ("role", "school", "is_active")
    search_fields = ("username", "email", "first_name", "last_name")

@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("action", "actor", "school", "target_type", "target_id", "created_at")
    list_filter = ("action", "school", "created_at")
    search_fields = ("action", "target_type", "target_id", "actor__username", "school__name")
    readonly_fields = ("actor", "school", "action", "target_type", "target_id", "metadata", "ip_address", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
