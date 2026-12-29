import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from accounts.permissions import IsAuthenticatedAndPasswordChanged
from rest_framework.response import Response
from rest_framework.views import APIView

from .partnership_models import RevenueAllocation
from .payout_models import PartnerPayout, PartnerPayoutEvent


def _platform_admin(user):
    return bool(user.is_authenticated and (user.is_superuser or getattr(user, "role", None) == "super_admin"))


def _totals(partner_name, currency):
    allocated = RevenueAllocation.objects.filter(partner_name__iexact=partner_name, currency=currency).aggregate(total=Sum("partner_amount"))["total"] or Decimal("0.00")
    paid = PartnerPayout.objects.filter(partner_name__iexact=partner_name, currency=currency, status=PartnerPayout.Status.PAID).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    reserved = PartnerPayout.objects.filter(partner_name__iexact=partner_name, currency=currency, status__in=[PartnerPayout.Status.REQUESTED, PartnerPayout.Status.APPROVED]).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    return {"allocated": allocated, "paid": paid, "reserved": reserved, "available": allocated - paid - reserved}


def _payout_data(payout):
    return {
        "id": payout.id, "partner_name": payout.partner_name, "currency": payout.currency,
        "amount": str(payout.amount), "payout_method": payout.payout_method,
        "destination_label": payout.destination_label, "status": payout.status,
        "payment_reference": payout.payment_reference, "rejection_reason": payout.rejection_reason,
        "requested_by": payout.requested_by.username,
        "approved_by": payout.approved_by.username if payout.approved_by else None,
        "paid_by": payout.paid_by.username if payout.paid_by else None,
        "created_at": payout.created_at, "approved_at": payout.approved_at,
        "paid_at": payout.paid_at, "rejected_at": payout.rejected_at,
        "events": [{"event": event.event_type, "performed_by": event.performed_by.username if event.performed_by else None, "note": event.note, "created_at": event.created_at} for event in payout.events.select_related("performed_by").all()],
    }


class PartnerPayoutView(APIView):
    permission_classes = [IsAuthenticatedAndPasswordChanged]

    def get(self, request):
        if not _platform_admin(request.user):
            return Response({"detail": "Platform administrator access is required."}, status=403)
        payouts = PartnerPayout.objects.select_related("requested_by", "approved_by", "paid_by")
        partner = request.query_params.get("partner")
        currency = request.query_params.get("currency")
        if partner:
            payouts = payouts.filter(partner_name__iexact=partner.strip())
        if currency:
            payouts = payouts.filter(currency=currency.upper())
        rows = [_payout_data(item) for item in payouts[:500]]
        balances = []
        keys = RevenueAllocation.objects.values_list("partner_name", "currency").distinct()
        for name, code in keys:
            if partner and name.casefold() != partner.strip().casefold():
                continue
            if currency and code != currency.upper():
                continue
            totals = _totals(name, code)
            balances.append({"partner_name": name, "currency": code, **{key: str(value.quantize(Decimal("0.01"))) for key, value in totals.items()}})
        return Response({"payouts": rows, "balances": balances})

    def post(self, request):
        if not _platform_admin(request.user):
            return Response({"detail": "Platform administrator access is required."}, status=403)
        try:
            partner = str(request.data.get("partner_name", "")).strip()
            currency = str(request.data.get("currency", "")).strip().upper()
            amount = Decimal(str(request.data.get("amount")))
            method = str(request.data.get("payout_method", "")).strip()
            destination = str(request.data.get("destination_label", "")).strip()
            if not partner or len(partner) > 180 or len(currency) != 3 or not currency.isalpha() or not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -2 or not method or len(method) > 40 or len(destination) > 120:
                raise ValueError
        except (InvalidOperation, ValueError, TypeError, ArithmeticError):
            return Response({"detail": "Provide a partner, three-letter currency, positive amount, payout method and valid optional destination label."}, status=400)
        with transaction.atomic():
            list(RevenueAllocation.objects.select_for_update().filter(partner_name__iexact=partner, currency=currency).values_list("id", flat=True))
            list(PartnerPayout.objects.select_for_update().filter(partner_name=partner, currency=currency).values_list("id", flat=True))
            totals = _totals(partner, currency)
            if amount > totals["available"]:
                return Response({"detail": "Requested payout exceeds the unreserved partner balance.", "available": str(totals["available"])}, status=409)
            payout = PartnerPayout.objects.create(partner_name=partner, currency=currency, amount=amount, payout_method=method, destination_label=destination, requested_by=request.user)
            PartnerPayoutEvent.objects.create(payout=payout, event_type=PartnerPayoutEvent.EventType.REQUESTED, performed_by=request.user, note="Payout request recorded.")
        return Response({"detail": "Payout request recorded and reserved pending approval.", "payout": _payout_data(payout)}, status=201)


class PartnerPayoutActionView(APIView):
    permission_classes = [IsAuthenticatedAndPasswordChanged]

    def post(self, request, payout_id, action):
        if not _platform_admin(request.user):
            return Response({"detail": "Platform administrator access is required."}, status=403)
        with transaction.atomic():
            try:
                payout = PartnerPayout.objects.select_for_update().select_related("requested_by", "approved_by", "paid_by").get(pk=payout_id)
            except PartnerPayout.DoesNotExist:
                return Response({"detail": "Payout record not found."}, status=404)
            now = timezone.now()
            if action == "approve":
                if payout.status != PartnerPayout.Status.REQUESTED:
                    return Response({"detail": "Only requested payouts can be approved."}, status=409)
                if payout.requested_by_id == request.user.id:
                    return Response({"detail": "A different platform administrator must approve this payout."}, status=409)
                payout.status = PartnerPayout.Status.APPROVED
                payout.approved_by = request.user
                payout.approved_at = now
                payout.save(update_fields=["status", "approved_by", "approved_at"])
                event = PartnerPayoutEvent.EventType.APPROVED
                note = "Payout approved by a second administrator."
            elif action == "paid":
                reference = str(request.data.get("payment_reference", "")).strip()
                if payout.status != PartnerPayout.Status.APPROVED:
                    return Response({"detail": "Only approved payouts can be marked paid."}, status=409)
                if not reference or len(reference) > 120:
                    return Response({"detail": "A valid external payment reference is required."}, status=400)
                if payout.approved_by_id == request.user.id:
                    return Response({"detail": "A different administrator must record payout completion."}, status=409)
                payout.status = PartnerPayout.Status.PAID
                payout.payment_reference = reference
                payout.paid_by = request.user
                payout.paid_at = now
                payout.save(update_fields=["status", "payment_reference", "paid_by", "paid_at"])
                event = PartnerPayoutEvent.EventType.PAID
                note = "External payout completion reference recorded."
            elif action == "reject":
                reason = str(request.data.get("reason", "")).strip()
                if payout.status != PartnerPayout.Status.REQUESTED or not reason or len(reason) > 500:
                    return Response({"detail": "Only requested payouts can be rejected; provide a reason of up to 500 characters."}, status=409)
                if payout.requested_by_id == request.user.id:
                    return Response({"detail": "A different platform administrator must reject this payout."}, status=409)
                payout.status = PartnerPayout.Status.REJECTED
                payout.rejection_reason = reason
                payout.rejected_at = now
                payout.save(update_fields=["status", "rejection_reason", "rejected_at"])
                event = PartnerPayoutEvent.EventType.REJECTED
                note = reason
            else:
                return Response({"detail": "Unsupported payout action."}, status=400)
            PartnerPayoutEvent.objects.create(payout=payout, event_type=event, performed_by=request.user, note=note)
        return Response({"detail": "Payout record updated.", "payout": _payout_data(payout)})


class PartnerFinancialStatementView(APIView):
    permission_classes = [IsAuthenticatedAndPasswordChanged]

    def get(self, request):
        if not _platform_admin(request.user):
            return Response({"detail": "Platform administrator access is required."}, status=403)
        start_raw, end_raw = request.query_params.get("from"), request.query_params.get("to")
        start = parse_date(start_raw) if start_raw else None
        end = parse_date(end_raw) if end_raw else None
        if (start_raw and start is None) or (end_raw and end is None) or (start and end and start > end):
            return Response({"detail": "Use valid YYYY-MM-DD dates with from not later than to."}, status=400)
        payout_rows = PartnerPayout.objects.select_related("requested_by", "approved_by", "paid_by").order_by("currency", "partner_name", "created_at")
        allocation_rows = RevenueAllocation.objects.select_related("school", "payment", "payment__invoice", "created_by").order_by("currency", "partner_name", "created_at")
        if start:
            payout_rows = payout_rows.filter(created_at__date__gte=start)
            allocation_rows = allocation_rows.filter(created_at__date__gte=start)
        if end:
            payout_rows = payout_rows.filter(created_at__date__lte=end)
            allocation_rows = allocation_rows.filter(created_at__date__lte=end)
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="zim-edu-partner-financial-statement.csv"'
        writer = csv.writer(response)
        writer.writerow(["Record type", "Date", "Partner", "School", "Invoice", "Currency", "Amount", "Partner share", "Platform share", "Status", "Payout method", "External payment reference", "Requested by", "Approved by", "Paid by", "Notes"])
        def safe(value):
            value = "" if value is None else str(value)
            return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
        for row in allocation_rows:
            writer.writerow(["Revenue allocation", row.created_at.isoformat(), safe(row.partner_name), safe(row.school.name), safe(row.payment.invoice.number), row.currency, row.gross_amount, row.partner_amount, row.platform_amount, "allocated", "", "", safe(row.created_by.username if row.created_by else ""), "", "", ""])
        for row in payout_rows:
            writer.writerow(["Partner payout", row.created_at.isoformat(), safe(row.partner_name), "", "", row.currency, row.amount, "", "", row.status, safe(row.payout_method), safe(row.payment_reference), safe(row.requested_by.username), safe(row.approved_by.username if row.approved_by else ""), safe(row.paid_by.username if row.paid_by else ""), safe(row.rejection_reason)])
        return response
