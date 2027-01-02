from decimal import Decimal, ROUND_HALF_UP
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import status
from accounts.permissions import IsAuthenticatedAndPasswordChanged
from rest_framework.response import Response
from rest_framework.views import APIView

from .commercial_models import PaymentRecord
from .models import School
from .partnership_models import PartnershipAgreement, RevenueAllocation


def is_platform_admin(user):
    return bool(user.is_authenticated and (user.is_superuser or getattr(user, "role", None) == "super_admin"))


def agreement_data(item):
    return {
        "id": item.id, "school": str(item.school_id), "school_name": item.school.name,
        "partner_name": item.partner_name, "reference": item.reference,
        "share_percentage": str(item.share_percentage), "starts_at": item.starts_at,
        "ends_at": item.ends_at, "is_active": item.is_active, "notes": item.notes,
        "created_at": item.created_at,
    }


def allocation_data(item):
    return {
        "id": item.id, "payment_id": item.payment_id, "invoice_number": item.payment.invoice.number,
        "school_id": str(item.school_id), "school_name": item.school.name,
        "partner_name": item.partner_name, "agreement_id": item.agreement_id,
        "currency": item.currency, "gross_amount": str(item.gross_amount),
        "partner_amount": str(item.partner_amount), "platform_amount": str(item.platform_amount),
        "created_at": item.created_at,
    }


class PartnershipAgreementView(APIView):
    permission_classes = [IsAuthenticatedAndPasswordChanged]

    def get(self, request):
        if not is_platform_admin(request.user):
            return Response({"detail": "Platform administrator access is required."}, status=403)
        rows = PartnershipAgreement.objects.select_related("school", "created_by")
        school_id = request.query_params.get("school")
        if school_id:
            rows = rows.filter(school_id=school_id)
        return Response([agreement_data(row) for row in rows])

    def post(self, request):
        if not is_platform_admin(request.user):
            return Response({"detail": "Platform administrator access is required."}, status=403)
        data = request.data
        try:
            school = School.objects.get(pk=data.get("school"), status=School.Status.APPROVED)
            partner_name = str(data.get("partner_name", "")).strip()
            percentage = Decimal(str(data.get("share_percentage")))
            starts_at = timezone.datetime.fromisoformat(str(data.get("starts_at")).replace("Z", "+00:00"))
            ends_raw = data.get("ends_at")
            ends_at = timezone.datetime.fromisoformat(str(ends_raw).replace("Z", "+00:00")) if ends_raw else None
            if not partner_name or len(partner_name) > 180 or not percentage.is_finite() or percentage < 0 or percentage > 100 or percentage.as_tuple().exponent < -2:
                raise ValueError
            if timezone.is_naive(starts_at) or (ends_at and (timezone.is_naive(ends_at) or ends_at <= starts_at)):
                raise ValueError
        except (School.DoesNotExist, ValueError, TypeError, ArithmeticError, OverflowError):
            return Response({"detail": "Provide an approved school, partner name, a 0–100 percentage, and valid timezone-aware dates."}, status=400)
        try:
            agreement = PartnershipAgreement.objects.create(
                school=school, partner_name=partner_name, reference=str(data.get("reference", "")).strip()[:80],
                share_percentage=percentage, starts_at=starts_at, ends_at=ends_at,
                is_active=True, notes=str(data.get("notes", "")).strip(),
                created_by=request.user,
            )
        except IntegrityError:
            return Response({"detail": "This school already has an active partnership agreement. Deactivate it before adding another."}, status=409)
        return Response(agreement_data(agreement), status=201)


class RevenueAllocationView(APIView):
    permission_classes = [IsAuthenticatedAndPasswordChanged]

    def get(self, request):
        rows = RevenueAllocation.objects.select_related("school", "agreement", "payment", "payment__invoice")
        if is_platform_admin(request.user):
            school_id = request.query_params.get("school")
            if school_id:
                rows = rows.filter(school_id=school_id)
        else:
            if getattr(request.user, "role", None) != "school_admin" or not getattr(request.user, "school_id", None) or not School.objects.filter(pk=request.user.school_id, status=School.Status.APPROVED).exists():
                return Response({"detail": "Only school administrators can view their school's allocation ledger."}, status=403)
            rows = rows.filter(school_id=request.user.school_id)
        return Response([allocation_data(item) for item in rows[:500]])

    def post(self, request):
        if not is_platform_admin(request.user):
            return Response({"detail": "Platform administrator access is required."}, status=403)
        payment_id = request.data.get("payment_id")
        try:
            with transaction.atomic():
                payment = PaymentRecord.objects.select_for_update().select_related("invoice", "invoice__school").get(pk=payment_id)
                if payment.status != PaymentRecord.Status.SUCCEEDED or payment.verified_at is None:
                    return Response({"detail": "Only successfully verified payments can be allocated."}, status=409)
                if payment.invoice.status != "paid" or payment.amount != payment.invoice.total or payment.currency != payment.invoice.currency:
                    return Response({"detail": "The payment invoice is not settled or the verified amount/currency does not match it."}, status=409)
                existing = RevenueAllocation.objects.filter(payment=payment).first()
                if existing:
                    return Response({"detail": "This payment already has a revenue allocation.", "allocation": allocation_data(existing)}, status=409)
                agreement = PartnershipAgreement.objects.select_for_update().filter(
                    school_id=payment.invoice.school_id, is_active=True,
                    starts_at__lte=payment.verified_at,
                ).filter(models_end_filter(payment.verified_at)).first()
                if agreement is None:
                    return Response({"detail": "No active partnership agreement covers the payment verification date."}, status=409)
                gross = payment.amount.quantize(Decimal("0.01"))
                partner = (gross * agreement.share_percentage / Decimal("100")).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                platform = gross - partner
                allocation = RevenueAllocation.objects.create(
                    payment=payment, school=payment.invoice.school, agreement=agreement,
                    partner_name=agreement.partner_name, currency=payment.currency,
                    gross_amount=gross, partner_amount=partner, platform_amount=platform,
                    created_by=request.user,
                )
        except PaymentRecord.DoesNotExist:
            return Response({"detail": "Payment record not found."}, status=404)
        except IntegrityError:
            existing = RevenueAllocation.objects.filter(payment_id=payment_id).select_related("school", "agreement", "payment", "payment__invoice").first()
            return Response({"detail": "This payment has already been allocated."}, status=409)
        return Response({"detail": "Revenue allocation recorded.", "allocation": allocation_data(allocation)}, status=201)


def models_end_filter(payment_date):
    from django.db.models import Q
    return Q(ends_at__isnull=True) | Q(ends_at__gt=payment_date)


class PartnershipAgreementDeactivateView(APIView):
    permission_classes = [IsAuthenticatedAndPasswordChanged]

    def post(self, request, agreement_id):
        if not is_platform_admin(request.user):
            return Response({"detail": "Platform administrator access is required."}, status=403)
        try:
            agreement = PartnershipAgreement.objects.get(pk=agreement_id)
        except PartnershipAgreement.DoesNotExist:
            return Response({"detail": "Partnership agreement not found."}, status=404)
        if not agreement.is_active:
            return Response({"detail": "This agreement is already inactive."}, status=409)
        agreement.is_active = False
        agreement.save(update_fields=["is_active"])
        return Response({"detail": "Partnership agreement deactivated.", "agreement": agreement_data(agreement)})
