from datetime import timedelta
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone
from django.utils.dateparse import parse_date
from accounts.permissions import IsAuthenticatedAndPasswordChanged
from rest_framework.response import Response
from rest_framework.views import APIView

from .commercial_models import PaymentRecord, SchoolInvoice, SchoolSubscription


def _platform_admin(user):
    return bool(user.is_superuser or getattr(user, "role", None) == "super_admin")


def _money(value):
    return str((value if value is not None else Decimal("0.00")).quantize(Decimal("0.01")))


def _school_scope(request):
    if _platform_admin(request.user):
        school_id = request.query_params.get("school")
        return SchoolInvoice.objects.all() if not school_id else SchoolInvoice.objects.filter(school_id=school_id)
    if getattr(request.user, "role", None) == "school_admin" and request.user.school_id:
        return SchoolInvoice.objects.filter(school_id=request.user.school_id)
    return None


class FinanceReportView(APIView):
    """Read-only financial reconciliation report with enforced school tenancy."""
    permission_classes = [IsAuthenticatedAndPasswordChanged]

    def get(self, request):
        invoices = _school_scope(request)
        if invoices is None:
            return Response({"detail": "Finance reporting is restricted to school and platform administrators."}, status=403)

        start_value = request.query_params.get("from")
        end_value = request.query_params.get("to")
        start_date = None
        end_date = None
        if start_value:
            try:
                start_date = parse_date(start_value)
            except (TypeError, ValueError):
                start_date = None
            if start_date is None:
                return Response({"detail": "The from date must use YYYY-MM-DD."}, status=400)
            invoices = invoices.filter(created_at__date__gte=start_date)
        if end_value:
            try:
                end_date = parse_date(end_value)
            except (TypeError, ValueError):
                end_date = None
            if end_date is None:
                return Response({"detail": "The to date must use YYYY-MM-DD."}, status=400)
            invoices = invoices.filter(created_at__date__lte=end_date)
        if start_date and end_date and start_date > end_date:
            return Response({"detail": "The from date cannot be later than the to date."}, status=400)

        invoice_groups = invoices.values("currency").annotate(
            invoice_count=Count("id"),
            issued_total=Sum("total", filter=Q(status=SchoolInvoice.Status.ISSUED)),
            paid_total=Sum("total", filter=Q(status=SchoolInvoice.Status.PAID)),
            outstanding_total=Sum("total", filter=Q(status=SchoolInvoice.Status.ISSUED)),
            overdue_count=Count("id", filter=Q(status=SchoolInvoice.Status.ISSUED, due_at__lt=timezone.now())),
        ).order_by("currency")

        invoice_ids = invoices.values("id")
        payments = PaymentRecord.objects.filter(invoice_id__in=invoice_ids)
        if start_date:
            payments = payments.filter(created_at__date__gte=start_date)
        if end_date:
            payments = payments.filter(created_at__date__lte=end_date)
        payment_groups = payments.values("currency").annotate(
            payment_count=Count("id"),
            received_total=Sum("amount", filter=Q(status=PaymentRecord.Status.SUCCEEDED)),
            pending_total=Sum("amount", filter=Q(status=PaymentRecord.Status.PENDING)),
            rejected_total=Sum("amount", filter=Q(status=PaymentRecord.Status.FAILED)),
        ).order_by("currency")

        currency_rows = {}
        for row in invoice_groups:
            currency_rows[row["currency"]] = {
                "currency": row["currency"],
                "invoice_count": row["invoice_count"],
                "issued_total": _money(row["issued_total"]),
                "paid_total": _money(row["paid_total"]),
                "outstanding_total": _money(row["outstanding_total"]),
                "overdue_count": row["overdue_count"],
                "received_total": "0.00",
                "pending_payment_total": "0.00",
                "rejected_payment_total": "0.00",
                "payment_count": 0,
            }
        for row in payment_groups:
            target = currency_rows.setdefault(row["currency"], {
                "currency": row["currency"], "invoice_count": 0,
                "issued_total": "0.00", "paid_total": "0.00",
                "outstanding_total": "0.00", "overdue_count": 0,
                "received_total": "0.00", "pending_payment_total": "0.00",
                "rejected_payment_total": "0.00", "payment_count": 0,
            })
            target.update({
                "received_total": _money(row["received_total"]),
                "pending_payment_total": _money(row["pending_total"]),
                "rejected_payment_total": _money(row["rejected_total"]),
                "payment_count": row["payment_count"],
            })

        recent_payments = payments.select_related(
            "invoice", "invoice__school", "verified_by"
        ).order_by("-created_at")[:20]
        payment_rows = [{
            "id": payment.id,
            "school_name": payment.invoice.school.name,
            "invoice_number": payment.invoice.number,
            "provider": payment.provider,
            "provider_reference": payment.provider_reference,
            "amount": str(payment.amount),
            "currency": payment.currency,
            "status": payment.status,
            "submitted_at": payment.created_at,
            "verified_at": payment.verified_at,
            "verified_by": payment.verified_by.username if payment.verified_by else None,
        } for payment in recent_payments]

        outstanding = invoices.filter(status=SchoolInvoice.Status.ISSUED).select_related("school").order_by("due_at", "-created_at")[:20]
        outstanding_rows = [{
            "id": invoice.id,
            "school_name": invoice.school.name,
            "number": invoice.number,
            "currency": invoice.currency,
            "total": str(invoice.total),
            "due_at": invoice.due_at,
            "overdue": bool(invoice.due_at and invoice.due_at < timezone.now()),
        } for invoice in outstanding]

        return Response({
            "generated_at": timezone.now(),
            "currency_summaries": list(currency_rows.values()),
            "recent_payments": payment_rows,
            "outstanding_invoices": outstanding_rows,
            "filters": {"from": start_value, "to": end_value},
        })


class SubscriptionRenewalMonitorView(APIView):
    """Read-only renewal watchlist; never silently extends or changes subscriptions."""
    permission_classes = [IsAuthenticatedAndPasswordChanged]

    def get(self, request):
        if not _platform_admin(request.user):
            return Response({"detail": "Platform administrator access is required."}, status=403)
        try:
            days = int(request.query_params.get("days", "30"))
        except (TypeError, ValueError):
            return Response({"detail": "days must be a whole number between 1 and 90."}, status=400)
        if days < 1 or days > 90:
            return Response({"detail": "days must be a whole number between 1 and 90."}, status=400)

        now = timezone.now()
        subscriptions = SchoolSubscription.objects.filter(
            status__in=[
                SchoolSubscription.Status.ACTIVE,
                SchoolSubscription.Status.TRIALING,
                SchoolSubscription.Status.PAST_DUE,
            ],
            ends_at__isnull=False,
            ends_at__lte=now + timedelta(days=days),
        ).select_related("school", "plan").order_by("ends_at")
        rows = [{
            "id": subscription.id,
            "school_id": str(subscription.school_id),
            "school_name": subscription.school.name,
            "plan_name": subscription.plan.name,
            "status": subscription.status,
            "ends_at": subscription.ends_at,
            "days_remaining": max(0, (subscription.ends_at.date() - now.date()).days),
            "expired": subscription.ends_at <= now,
            "auto_renew": subscription.auto_renew,
        } for subscription in subscriptions]
        return Response({"window_days": days, "generated_at": now, "subscriptions": rows})
