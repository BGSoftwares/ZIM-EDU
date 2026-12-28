from django.contrib import admin
from .commercial_models import SubscriptionPlan, SchoolSubscription, SchoolInvoice, PaymentRecord


@admin.register(SubscriptionPlan)
class SubscriptionPlanAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "currency", "price", "billing_interval", "is_active")
    list_filter = ("is_active", "billing_interval", "currency")
    search_fields = ("name", "code")


@admin.register(SchoolSubscription)
class SchoolSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("school", "plan", "status", "starts_at", "ends_at")
    list_filter = ("status", "plan")
    search_fields = ("school__name", "plan__name")
    readonly_fields = ("created_at", "updated_at")


@admin.register(SchoolInvoice)
class SchoolInvoiceAdmin(admin.ModelAdmin):
    list_display = ("number", "school", "total", "currency", "status", "issued_at", "due_at")
    list_filter = ("status", "currency")
    search_fields = ("number", "school__name")
    readonly_fields = ("created_at",)


@admin.register(PaymentRecord)
class PaymentRecordAdmin(admin.ModelAdmin):
    list_display = ("provider_reference", "invoice", "amount", "currency", "status", "verified_at")
    list_filter = ("status", "provider", "currency")
    search_fields = ("provider_reference", "invoice__number")
    readonly_fields = ("provider", "provider_reference", "amount", "currency", "status", "verified_at", "created_at")
