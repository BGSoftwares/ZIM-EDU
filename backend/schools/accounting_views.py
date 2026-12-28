import csv
from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.utils.dateparse import parse_date
from accounts.permissions import IsAuthenticatedAndPasswordChanged
from rest_framework.response import Response
from rest_framework.views import APIView

from .accounting_models import SchoolCashbookEntry
from .models import School


def _platform_admin(user):
    return bool(user.is_superuser or getattr(user, "role", None) == "super_admin")


def _school_finance_user(user):
    return getattr(user, "role", None) in {"school_admin", "finance_officer"} and bool(user.school_id)


def _csv_cell(value):
    text = str(value if value is not None else "")
    return "'" + text if text.startswith(("=", "+", "-", "@", "\t", "\r")) else text


def _entry_data(entry):
    return {
        "id": entry.id, "school_id": str(entry.school_id), "direction": entry.direction,
        "category": entry.category, "amount": str(entry.amount), "currency": entry.currency,
        "transaction_date": entry.transaction_date.isoformat(), "reference": entry.reference,
        "description": entry.description, "reversal_of": entry.reversal_of_id,
        "recorded_by": entry.recorded_by.username, "created_at": entry.created_at,
    }


def _scope(request):
    if _platform_admin(request.user):
        qs = SchoolCashbookEntry.objects.select_related("school", "recorded_by", "reversal_of")
        school_id = request.query_params.get("school")
        if school_id:
            try:
                qs = qs.filter(school_id=school_id)
            except (ValueError, ValidationError):
                return qs.none()
        return qs
    if _school_finance_user(request.user) and request.user.school.status == School.Status.APPROVED:
        return SchoolCashbookEntry.objects.filter(school_id=request.user.school_id).select_related("school", "recorded_by", "reversal_of")
    return None


def _filtered(request):
    entries = _scope(request)
    if entries is None:
        return None, Response({"detail": "School finance access is required."}, status=403)
    for param, field in (("from", "transaction_date__gte"), ("to", "transaction_date__lte")):
        raw = request.query_params.get(param)
        if raw:
            parsed = parse_date(raw)
            if parsed is None:
                return None, Response({"detail": f"{param} must use YYYY-MM-DD."}, status=400)
            entries = entries.filter(**{field: parsed})
    start, end = request.query_params.get("from"), request.query_params.get("to")
    if start and end and parse_date(start) > parse_date(end):
        return None, Response({"detail": "The from date cannot be later than the to date."}, status=400)
    direction = request.query_params.get("direction")
    if direction:
        if direction not in SchoolCashbookEntry.Direction.values:
            return None, Response({"detail": "direction must be income or expense."}, status=400)
        entries = entries.filter(direction=direction)
    currency = request.query_params.get("currency")
    if currency:
        entries = entries.filter(currency=currency.strip().upper())
    return entries, None


class SchoolCashbookView(APIView):
    permission_classes = [IsAuthenticatedAndPasswordChanged]

    def get(self, request):
        entries, error = _filtered(request)
        if error:
            return error
        rows = list(entries[:500])
        totals = entries.values("currency").annotate(
            income=Sum("amount", filter=Q(direction=SchoolCashbookEntry.Direction.INCOME)),
            expenses=Sum("amount", filter=Q(direction=SchoolCashbookEntry.Direction.EXPENSE)),
        ).order_by("currency")
        return Response({
            "entries": [_entry_data(item) for item in rows],
            "currency_summaries": [{
                "currency": item["currency"],
                "income": format((item["income"] or Decimal("0.00")).quantize(Decimal("0.01")), ".2f"),
                "expenses": format((item["expenses"] or Decimal("0.00")).quantize(Decimal("0.01")), ".2f"),
                "net": format(((item["income"] or Decimal("0.00")) - (item["expenses"] or Decimal("0.00"))).quantize(Decimal("0.01")), ".2f"),
            } for item in totals],
            "limit": 500,
        })

    def post(self, request):
        user = request.user
        if not _school_finance_user(user) or user.school.status != School.Status.APPROVED:
            return Response({"detail": "Only an approved school's administrator or finance officer can record cashbook entries."}, status=403)
        data = request.data
        try:
            direction = str(data.get("direction", "")).strip()
            category = str(data.get("category", "")).strip()
            amount = Decimal(str(data.get("amount", "")))
            currency = str(data.get("currency", "")).strip().upper()
            transaction_date = parse_date(str(data.get("transaction_date", "")))
            reference = str(data.get("reference", "")).strip()
            description = str(data.get("description", "")).strip()
            reversal_raw = data.get("reversal_of")
            if direction not in SchoolCashbookEntry.Direction.values or not category or len(category) > 40:
                raise ValueError
            if not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -2:
                raise ValueError
            if len(currency) != 3 or not currency.isascii() or not currency.isalpha() or transaction_date is None:
                raise ValueError
            if len(reference) > 100 or not description or len(description) > 500:
                raise ValueError
        except (InvalidOperation, ValueError, TypeError, ArithmeticError):
            return Response({"detail": "Provide a valid direction, category, positive amount (2 decimal places maximum), three-letter currency, transaction date and description."}, status=400)

        try:
            with transaction.atomic():
                reversal = None
                if reversal_raw not in (None, ""):
                    try:
                        reversal = SchoolCashbookEntry.objects.select_for_update().get(pk=int(reversal_raw), school_id=user.school_id)
                    except (SchoolCashbookEntry.DoesNotExist, TypeError, ValueError):
                        return Response({"detail": "The original entry was not found in your school."}, status=404)
                    if hasattr(reversal, "reversal") or reversal.amount != amount or reversal.currency != currency or reversal.direction == direction:
                        return Response({"detail": "A reversal must exactly offset an unreversed entry using the same amount and currency and the opposite direction."}, status=409)
                    if reference:
                        return Response({"detail": "Reversal entries cannot reuse a transaction reference."}, status=400)
                entry = SchoolCashbookEntry.objects.create(
                    school=user.school, direction=direction, category=category, amount=amount,
                    currency=currency, transaction_date=transaction_date, reference=reference,
                    description=description, reversal_of=reversal, recorded_by=user,
                )
        except IntegrityError:
            return Response({"detail": "This transaction reference already exists in your school or the entry has already been reversed."}, status=409)
        return Response({"detail": "Cashbook entry recorded.", "entry": _entry_data(entry)}, status=201)


class SchoolCashbookExportView(APIView):
    permission_classes = [IsAuthenticatedAndPasswordChanged]

    def get(self, request):
        entries, error = _filtered(request)
        if error:
            return error
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="zim-edu-school-cashbook.csv"'
        writer = csv.writer(response)
        writer.writerow(["Date", "Direction", "Category", "Amount", "Currency", "Reference", "Description", "Reversal of", "Recorded by"])
        for item in entries[:5000]:
            writer.writerow([
                item.transaction_date, item.direction, _csv_cell(item.category), item.amount,
                item.currency, _csv_cell(item.reference), _csv_cell(item.description),
                item.reversal_of_id or "", _csv_cell(item.recorded_by.username),
            ])
        response["Cache-Control"] = "private, no-store"
        return response
