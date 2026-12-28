from django.contrib import admin, messages
from django.db import transaction
from django.utils import timezone
from .commercial_models import SubscriptionPlan, SchoolSubscription, SchoolInvoice, PaymentRecord, BillingNotification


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
    readonly_fields = ("provider", "provider_reference", "amount", "currency", "status", "verified_at", "verified_by", "created_at")
    actions = ("verify_ecocash_payments",)

    @admin.action(description="Verify selected EcoCash payments and mark invoices paid")
    def verify_ecocash_payments(self, request, queryset):
        if not (request.user.is_superuser or getattr(request.user, "role", None) == "super_admin"):
            self.message_user(request, "Platform administrator access is required.", level=messages.ERROR)
            return
        verified = 0
        skipped = 0
        for candidate in queryset.filter(provider="ecocash", status="pending").select_related("invoice"):
            with transaction.atomic():
                payment = type(candidate).objects.select_for_update().select_related("invoice").get(pk=candidate.pk)
                invoice = type(payment.invoice).objects.select_for_update().get(pk=payment.invoice_id)
                if payment.status != "pending" or invoice.status != "issued" or payment.amount != invoice.total or payment.currency != invoice.currency:
                    skipped += 1
                    continue
                payment.status = "succeeded"
                payment.verified_at = timezone.now()
                payment.verified_by = request.user
                payment.save(update_fields=("status", "verified_at", "verified_by"))
                invoice.status = "paid"
                invoice.paid_at = payment.verified_at
                invoice.save(update_fields=("status", "paid_at"))
                verified += 1
        self.message_user(request, f"Verified {verified} payment(s); skipped {skipped} payment(s).", level=messages.SUCCESS if verified else messages.WARNING)

    def has_view_permission(self, request, obj=None):
        return bool(request.user.is_superuser or getattr(request.user, "role", None) == "super_admin")

    def has_change_permission(self, request, obj=None):
        return bool(request.user.is_superuser or getattr(request.user, "role", None) == "super_admin")


@admin.register(BillingNotification)
class BillingNotificationAdmin(admin.ModelAdmin):
    list_display = ("title", "school", "user", "event_type", "email_status", "read_at", "created_at")
    list_filter = ("event_type", "email_status", "created_at")
    search_fields = ("school__name", "user__email", "title", "idempotency_key")
    readonly_fields = ("user", "school", "subscription", "event_type", "title", "message", "idempotency_key", "read_at", "email_status", "email_sent_at", "email_error", "created_at")

    def has_add_permission(self, request):
        return False

    def has_view_permission(self, request, obj=None):
        return bool(request.user.is_superuser or getattr(request.user, "role", None) == "super_admin")

    def has_change_permission(self, request, obj=None):
        return False


from .partnership_models import PartnershipAgreement, RevenueAllocation

@admin.register(PartnershipAgreement)
class PartnershipAgreementAdmin(admin.ModelAdmin):
    list_display = ('school', 'partner_name', 'share_percentage', 'starts_at', 'ends_at', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('school__name', 'partner_name', 'reference')
    readonly_fields = ('school', 'partner_name', 'reference', 'share_percentage', 'starts_at', 'ends_at', 'is_active', 'notes', 'created_by', 'created_at')
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False

@admin.register(RevenueAllocation)
class RevenueAllocationAdmin(admin.ModelAdmin):
    list_display = ('school', 'partner_name', 'currency', 'gross_amount', 'partner_amount', 'platform_amount', 'created_at')
    list_filter = ('currency', 'created_at')
    search_fields = ('school__name', 'partner_name', 'payment__provider_reference', 'payment__invoice__number')
    readonly_fields = ('payment', 'school', 'agreement', 'partner_name', 'currency', 'gross_amount', 'partner_amount', 'platform_amount', 'created_by', 'created_at')
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False


from .payout_models import PartnerPayout, PartnerPayoutEvent

@admin.register(PartnerPayout)
class PartnerPayoutAdmin(admin.ModelAdmin):
    list_display = ('partner_name', 'currency', 'amount', 'status', 'requested_by', 'approved_by', 'paid_at')
    list_filter = ('status', 'currency', 'payout_method')
    search_fields = ('partner_name', 'payment_reference', 'destination_label')
    readonly_fields = ('partner_name', 'currency', 'amount', 'payout_method', 'destination_label', 'status', 'payment_reference', 'rejection_reason', 'requested_by', 'approved_by', 'paid_by', 'created_at', 'approved_at', 'paid_at', 'rejected_at')
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
    def has_view_permission(self, request, obj=None): return bool(request.user.is_superuser or getattr(request.user, 'role', None) == 'super_admin')

@admin.register(PartnerPayoutEvent)
class PartnerPayoutEventAdmin(admin.ModelAdmin):
    list_display = ('payout', 'event_type', 'performed_by', 'created_at')
    readonly_fields = ('payout', 'event_type', 'performed_by', 'note', 'created_at')
    def has_add_permission(self, request): return False
    def has_change_permission(self, request, obj=None): return False
    def has_delete_permission(self, request, obj=None): return False
    def has_view_permission(self, request, obj=None): return bool(request.user.is_superuser or getattr(request.user, 'role', None) == 'super_admin')


from .accounting_models import SchoolCashbookEntry


@admin.register(SchoolCashbookEntry)
class SchoolCashbookEntryAdmin(admin.ModelAdmin):
    list_display = ("school", "transaction_date", "direction", "category", "amount", "currency", "recorded_by")
    list_filter = ("direction", "currency", "transaction_date")
    search_fields = ("school__name", "category", "reference", "description", "recorded_by__username")
    readonly_fields = ("school", "direction", "category", "amount", "currency", "transaction_date", "reference", "description", "reversal_of", "recorded_by", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return bool(request.user.is_superuser or getattr(request.user, "role", None) == "super_admin")
