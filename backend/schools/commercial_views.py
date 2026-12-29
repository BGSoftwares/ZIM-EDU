from decimal import Decimal
from uuid import uuid4

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsPlatformAdministrator, IsApprovedSchoolMember, IsAuthenticatedAndPasswordChanged
from .models import School
from .commercial_models import SubscriptionPlan, SchoolSubscription, SchoolInvoice, PaymentRecord


class SubscriptionPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionPlan
        fields = ["id", "code", "name", "description", "currency", "price", "billing_interval", "max_students", "features", "is_active"]
        read_only_fields = ["id"]


class SchoolSubscriptionSerializer(serializers.ModelSerializer):
    plan = SubscriptionPlanSerializer(read_only=True)
    school_name = serializers.CharField(source="school.name", read_only=True)

    class Meta:
        model = SchoolSubscription
        fields = ["id", "school", "school_name", "plan", "status", "starts_at", "ends_at", "auto_renew", "created_at"]
        read_only_fields = fields


class SchoolInvoiceSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source="school.name", read_only=True)

    class Meta:
        model = SchoolInvoice
        fields = ["id", "number", "school", "school_name", "subscription", "currency", "subtotal", "tax", "total", "status", "issued_at", "due_at", "paid_at", "created_at"]
        read_only_fields = fields


class PaymentRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentRecord
        fields = ["id", "provider", "provider_reference", "amount", "currency", "status", "verified_at", "verified_by", "created_at"]
        read_only_fields = fields



class SchoolEntitlementsView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        from django.conf import settings
        from .entitlements import current_subscription

        subscription = current_subscription(request.user.school_id)
        enforcement = bool(getattr(settings, "BILLING_ENFORCEMENT_ENABLED", False))
        if subscription is None:
            return Response({
                "enforcement_enabled": enforcement,
                "subscription_status": "required" if enforcement else "not_assigned",
                "plan": None, "features": [], "max_students": None,
            })
        return Response({
            "enforcement_enabled": enforcement,
            "subscription_status": subscription.status,
            "plan": {
                "code": subscription.plan.code,
                "name": subscription.plan.name,
                "currency": subscription.plan.currency,
                "billing_interval": subscription.plan.billing_interval,
                "max_students": subscription.plan.max_students,
            },
            "features": subscription.plan.features,
            "max_students": subscription.plan.max_students,
            "starts_at": subscription.starts_at,
            "ends_at": subscription.ends_at,
        })


class InvoiceReceiptView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request, invoice_id):
        if getattr(request.user, "role", None) != "school_admin":
            return Response({"detail": "Only the school administrator can view payment receipts."}, status=403)
        from django.http import HttpResponse
        from django.utils.html import escape
        from .commercial_models import SchoolInvoice, PaymentRecord

        invoice = SchoolInvoice.objects.filter(
            pk=invoice_id, school_id=request.user.school_id
        ).select_related("school").first()
        if invoice is None:
            return Response({"detail": "Invoice not found."}, status=404)
        if invoice.status != SchoolInvoice.Status.PAID:
            return Response({"detail": "A receipt is available only after the invoice is paid."}, status=409)
        payments = PaymentRecord.objects.filter(
            invoice=invoice, status=PaymentRecord.Status.SUCCEEDED,
            verified_at__isnull=False,
        )
        if not payments.exists():
            return Response({"detail": "Verified payment evidence is not available for this invoice."}, status=409)
        rows = "".join(
            "<tr><td>{}</td><td>{}</td><td>{} {:.2f}</td><td>{}</td></tr>".format(
                escape(payment.provider), escape(payment.provider_reference),
                escape(payment.currency), payment.amount,
                escape(payment.verified_at.isoformat()),
            )
            for payment in payments
        )
        html = """<!doctype html><html lang="en"><head><meta charset="utf-8">
        <meta name="viewport" content="width=device-width,initial-scale=1">
        <title>Receipt {number}</title><style>
        body{{font:16px Arial,sans-serif;max-width:760px;margin:40px auto;padding:0 20px;color:#172033}}
        table{{width:100%;border-collapse:collapse;margin-top:24px}}td,th{{padding:10px;border-bottom:1px solid #ddd;text-align:left}}
        .total{{font-size:1.3rem;font-weight:bold}}@media print{{button{{display:none}}body{{margin:0}}}}
        </style></head><body><h1>ZIM EDU</h1><p>Official payment receipt</p>
        <h2>{number}</h2><p>{school}</p><p>Issued: {issued}</p>
        <p class="total">Paid: {currency} {total:.2f}</p><h3>Verified payment(s)</h3>
        <table><thead><tr><th>Provider</th><th>Reference</th><th>Amount</th><th>Verified</th></tr></thead>
        <tbody>{rows}</tbody></table><p>Generated from verified server-side payment records.</p>
        <button onclick="window.print()">Print / Save as PDF</button></body></html>""".format(
            number=escape(invoice.number), school=escape(invoice.school.name),
            issued=escape(invoice.issued_at.isoformat() if invoice.issued_at else "—"),
            currency=escape(invoice.currency), total=invoice.total, rows=rows,
        )
        response = HttpResponse(html, content_type="text/html; charset=utf-8")
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class SubscriptionPlanListCreateView(APIView):
    permission_classes = [IsAuthenticatedAndPasswordChanged]

    def get_permissions(self):
        if self.request.method not in ("GET", "HEAD", "OPTIONS"):
            return [IsPlatformAdministrator()]
        return [IsAuthenticatedAndPasswordChanged()]

    def get(self, request):
        plans = SubscriptionPlan.objects.filter(is_active=True)
        return Response(SubscriptionPlanSerializer(plans, many=True).data)

    def post(self, request):
        serializer = SubscriptionPlanSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        plan = serializer.save()
        return Response(SubscriptionPlanSerializer(plan).data, status=status.HTTP_201_CREATED)


class SchoolSubscriptionView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        if request.user.is_superuser or getattr(request.user, "role", None) == "super_admin":
            school_id = request.query_params.get("school")
        else:
            if getattr(request.user, "role", None) != "school_admin":
                return Response({"detail": "Only school administrators can view subscription details."}, status=403)
            school_id = request.user.school_id
        if not school_id:
            return Response({"detail": "A school query parameter is required."}, status=400)
        subscriptions = SchoolSubscription.objects.filter(school_id=school_id).select_related("school", "plan")
        return Response(SchoolSubscriptionSerializer(subscriptions, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or getattr(request.user, "role", None) == "super_admin"):
            return Response({"detail": "Platform administrator access is required."}, status=403)
        school_id = request.data.get("school")
        plan_id = request.data.get("plan")
        try:
            school = School.objects.get(pk=school_id, status=School.Status.APPROVED)
            plan = SubscriptionPlan.objects.get(pk=plan_id, is_active=True)
        except (School.DoesNotExist, SubscriptionPlan.DoesNotExist, ValueError, TypeError):
            return Response({"detail": "Select an approved school and an active plan."}, status=400)
        try:
            with transaction.atomic():
                subscription = SchoolSubscription.objects.create(
                    school=school, plan=plan, status=SchoolSubscription.Status.ACTIVE,
                    starts_at=timezone.now(), created_by=request.user,
                )
        except IntegrityError:
            return Response({"detail": "This school already has a current subscription. End it before assigning another."}, status=409)
        return Response(SchoolSubscriptionSerializer(subscription).data, status=201)


class SchoolInvoiceListCreateView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        if request.user.is_superuser or getattr(request.user, "role", None) == "super_admin":
            school_id = request.query_params.get("school")
        else:
            if getattr(request.user, "role", None) != "school_admin":
                return Response({"detail": "Only school administrators can view invoices."}, status=403)
            school_id = request.user.school_id
        if not school_id:
            return Response({"detail": "A school query parameter is required."}, status=400)
        invoices = SchoolInvoice.objects.filter(school_id=school_id).select_related("school", "subscription")
        return Response(SchoolInvoiceSerializer(invoices, many=True).data)

    def post(self, request):
        if not (request.user.is_superuser or getattr(request.user, "role", None) == "super_admin"):
            return Response({"detail": "Platform administrator access is required."}, status=403)
        school_id = request.data.get("school")
        try:
            school = School.objects.get(pk=school_id, status=School.Status.APPROVED)
        except (School.DoesNotExist, ValueError, TypeError):
            return Response({"detail": "An approved school is required."}, status=400)
        try:
            subtotal = Decimal(str(request.data.get("subtotal")))
            tax = Decimal(str(request.data.get("tax", "0")))
            currency = str(request.data.get("currency", "USD")).upper()
            if not subtotal.is_finite() or not tax.is_finite() or subtotal < 0 or tax < 0 or len(currency) != 3 or not currency.isalpha() or subtotal.as_tuple().exponent < -2 or tax.as_tuple().exponent < -2:
                raise ValueError
        except (ValueError, TypeError, ArithmeticError):
            return Response({"detail": "Provide valid non-negative subtotal and tax amounts and a three-letter currency."}, status=400)
        subscription = None
        subscription_id = request.data.get("subscription")
        if subscription_id:
            try:
                subscription = SchoolSubscription.objects.get(pk=subscription_id, school=school)
            except (SchoolSubscription.DoesNotExist, ValueError, TypeError):
                return Response({"detail": "The subscription does not belong to the selected school."}, status=400)
        due_at_value = request.data.get("due_at")
        due_at = parse_datetime(due_at_value) if due_at_value else None
        if due_at_value and due_at is None:
            return Response({"detail": "due_at must be a valid ISO 8601 datetime."}, status=400)
        invoice = SchoolInvoice.objects.create(
            school=school, subscription=subscription,
            number=f"ZEDU-{timezone.now():%Y%m%d}-{uuid4().hex[:8].upper()}",
            currency=currency, subtotal=subtotal, tax=tax, total=subtotal + tax,
            status=SchoolInvoice.Status.ISSUED, issued_at=timezone.now(), due_at=due_at,
        )
        return Response(SchoolInvoiceSerializer(invoice).data, status=201)


class InvoicePaymentListView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request, invoice_id):
        try:
            invoice = SchoolInvoice.objects.get(pk=invoice_id)
        except SchoolInvoice.DoesNotExist:
            return Response({"detail": "Invoice not found."}, status=404)
        if not (request.user.is_superuser or getattr(request.user, "role", None) == "super_admin" or (
            getattr(request.user, "role", None) == "school_admin" and request.user.school_id == invoice.school_id
        )):
            return Response({"detail": "You do not have access to this invoice."}, status=403)
        payments = PaymentRecord.objects.filter(invoice=invoice)
        return Response(PaymentRecordSerializer(payments, many=True).data)

    def post(self, request, invoice_id):
        if getattr(request.user, "role", None) != "school_admin":
            return Response({"detail": "Only the school administrator can submit an EcoCash payment reference."}, status=403)
        try:
            invoice = SchoolInvoice.objects.get(pk=invoice_id, school_id=request.user.school_id)
        except SchoolInvoice.DoesNotExist:
            return Response({"detail": "Invoice not found."}, status=404)
        if invoice.status != SchoolInvoice.Status.ISSUED:
            return Response({"detail": "Only an issued, unpaid invoice can receive a payment submission."}, status=409)
        reference = str(request.data.get("provider_reference", "")).strip()
        if not reference or len(reference) > 120:
            return Response({"detail": "Enter the EcoCash transaction reference exactly as shown in your confirmation message."}, status=400)
        if PaymentRecord.objects.filter(invoice=invoice, status=PaymentRecord.Status.PENDING).exists():
            return Response({"detail": "A payment reference is already awaiting verification for this invoice."}, status=409)
        if PaymentRecord.objects.filter(provider_reference=reference).exists():
            return Response({"detail": "This transaction reference has already been submitted."}, status=409)
        try:
            payment = PaymentRecord.objects.create(
                invoice=invoice, provider="ecocash", provider_reference=reference,
                amount=invoice.total, currency=invoice.currency,
                status=PaymentRecord.Status.PENDING,
            )
        except IntegrityError:
            return Response({"detail": "This transaction reference has already been submitted."}, status=409)
        return Response({
            "detail": "EcoCash reference submitted. Your payment remains pending until the platform administrator verifies it.",
            "payment": PaymentRecordSerializer(payment).data,
        }, status=201)


class EcoCashPaymentInstructionsView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        from django.conf import settings
        return Response({
            "provider": "EcoCash",
            "receiver_number": settings.ECOCASH_RECEIVER_NUMBER,
            "currency_note": "Pay the exact invoice total in the invoice currency. Confirm any conversion with the platform administrator before sending.",
            "instructions": [
                "Open EcoCash on your phone and send the exact invoice amount to the recipient number shown.",
                "Use the invoice number as the payment description where supported.",
                "Keep the EcoCash confirmation SMS and transaction reference.",
                "Return to this invoice in ZIM EDU and submit the transaction reference.",
                "Your invoice is not marked paid until the platform administrator verifies the transaction.",
            ],
        })


class InvoicePaymentVerificationView(APIView):
    permission_classes = [IsPlatformAdministrator]

    def get(self, request):
        pending = PaymentRecord.objects.filter(
            status=PaymentRecord.Status.PENDING, provider="ecocash"
        ).select_related("invoice", "invoice__school").order_by("created_at")
        return Response([{
            "id": payment.id,
            "invoice_id": payment.invoice_id,
            "invoice_number": payment.invoice.number,
            "school_name": payment.invoice.school.name,
            "provider_reference": payment.provider_reference,
            "amount": str(payment.amount),
            "currency": payment.currency,
            "submitted_at": payment.created_at,
        } for payment in pending])

    def post(self, request, payment_id):
        decision = str(request.data.get("decision", "")).lower()
        if decision not in ("verify", "reject"):
            return Response({"detail": "Decision must be verify or reject."}, status=400)
        with transaction.atomic():
            try:
                payment = PaymentRecord.objects.select_for_update().select_related("invoice").get(pk=payment_id)
            except PaymentRecord.DoesNotExist:
                return Response({"detail": "Payment submission not found."}, status=404)
            invoice = SchoolInvoice.objects.select_for_update().get(pk=payment.invoice_id)
            if payment.status != PaymentRecord.Status.PENDING:
                return Response({"detail": "This payment submission has already been reviewed."}, status=409)
            if decision == "verify":
                if invoice.status != SchoolInvoice.Status.ISSUED:
                    return Response({"detail": "The invoice is not awaiting payment."}, status=409)
                if payment.amount != invoice.total or payment.currency != invoice.currency:
                    return Response({"detail": "Payment amount or currency does not match the invoice."}, status=409)
                payment.status = PaymentRecord.Status.SUCCEEDED
                payment.verified_at = timezone.now()
                payment.verified_by = request.user
                invoice.status = SchoolInvoice.Status.PAID
                invoice.paid_at = payment.verified_at
                invoice.save(update_fields=["status", "paid_at"])
            else:
                payment.status = PaymentRecord.Status.FAILED
                payment.verified_at = timezone.now()
                payment.verified_by = request.user
            payment.save(update_fields=["status", "verified_at", "verified_by"])
        return Response({"detail": "Payment verified and invoice marked paid." if decision == "verify" else "Payment submission rejected.", "payment": PaymentRecordSerializer(payment).data})
