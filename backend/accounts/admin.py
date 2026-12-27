from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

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
