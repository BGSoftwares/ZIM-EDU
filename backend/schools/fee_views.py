from decimal import Decimal, InvalidOperation
from uuid import uuid4

from django.db import IntegrityError, transaction
from django.db.models import Sum
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.html import escape
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.audit import record_audit_event
from accounts.permissions import IsApprovedSchoolMember
from .accounting_models import SchoolCashbookEntry
from .academic_models import AcademicYear, Term, ClassGroup, Enrollment, ParentStudentLink
from .fee_models import FeeSchedule, FeeScheduleItem, LearnerFeeInvoice, LearnerFeeInvoiceItem, LearnerFeePayment
from .models import School


def _finance(user):
    return getattr(user, "role", None) in {"school_admin", "finance_officer"} and bool(user.school_id)


def _money(value):
    return str((value or Decimal("0.00")).quantize(Decimal("0.01")))


def _invoice_payload(invoice, include_student=False):
    paid = invoice.payments.filter(status=LearnerFeePayment.Status.VERIFIED).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    pending = invoice.payments.filter(status=LearnerFeePayment.Status.PENDING).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    data = {
        "id": invoice.id, "number": invoice.number, "currency": invoice.currency, "total": _money(invoice.total),
        "paid": _money(paid), "pending": _money(pending), "balance": _money(max(Decimal("0.00"), invoice.total-paid)),
        "status": invoice.status, "due_at": invoice.due_at, "issued_at": invoice.issued_at,
        "term": invoice.term.name, "academic_year": invoice.academic_year.name, "class_name": invoice.class_group.name,
        "items": [{"description": item.description, "amount": _money(item.amount)} for item in invoice.items.all()],
        "payments": [{"id": payment.id, "provider": payment.provider, "reference": payment.provider_reference,
                      "amount": _money(payment.amount), "currency": payment.currency, "status": payment.status,
                      "submitted_at": payment.created_at, "reviewed_at": payment.reviewed_at}
                     for payment in invoice.payments.all()],
    }
    if include_student:
        data["student"] = {"id": invoice.student_id, "name": invoice.student.get_full_name() or invoice.student.username}
    return data


class FeeScheduleView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        if not _finance(request.user):
            return Response({"detail": "School finance access is required."}, status=403)
        from .academic_models import AcademicYear, Term, ClassGroup
        schedules = FeeSchedule.objects.filter(school_id=request.user.school_id).select_related("term", "class_group").prefetch_related("items")
        return Response({
            "schedules": [{"id": item.id, "name": item.name, "class_group": item.class_group.name, "term": item.term.name,
                           "currency": item.currency, "is_active": item.is_active,
                           "items": [{"description": line.description, "amount": _money(line.amount)} for line in item.items.all()]}
                          for item in schedules],
            "academic_years": [{"id": year.id, "name": year.name} for year in AcademicYear.objects.filter(school_id=request.user.school_id)],
            "terms": [{"id": term.id, "name": term.name, "academic_year": term.academic_year_id} for term in Term.objects.filter(school_id=request.user.school_id)],
            "classes": [{"id": group.id, "name": group.name, "academic_year": group.academic_year_id} for group in ClassGroup.objects.filter(school_id=request.user.school_id)],
        })

    @transaction.atomic
    def post(self, request):
        user = request.user
        if user.role != "school_admin":
            return Response({"detail": "Only the school administrator can create fee schedules."}, status=403)
        try:
            year_id, term_id, class_id = int(request.data["academic_year"]), int(request.data["term"]), int(request.data["class_group"])
            year = AcademicYear.objects.get(pk=year_id, school=user.school)
            term = Term.objects.get(pk=term_id, school=user.school, academic_year=year)
            class_group = ClassGroup.objects.get(pk=class_id, school=user.school, academic_year=year)
        except (KeyError, ValueError, TypeError, AcademicYear.DoesNotExist, Term.DoesNotExist, ClassGroup.DoesNotExist):
            return Response({"detail": "Select an academic year, matching term and class belonging to your school."}, status=400)
        name = str(request.data.get("name", "")).strip()[:140]
        currency = str(request.data.get("currency", "USD")).strip().upper()
        lines = request.data.get("items")
        if not name or len(currency) != 3 or not currency.isalpha() or not isinstance(lines, list) or not lines:
            return Response({"detail": "Provide a name, currency and at least one fee item."}, status=400)
        parsed = []
        try:
            for line in lines:
                desc = str(line["description"]).strip()[:160]
                amount = Decimal(str(line["amount"]))
                if not desc or not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -2:
                    raise ValueError
                parsed.append((desc, amount))
        except (KeyError, ValueError, TypeError, InvalidOperation):
            return Response({"detail": "Fee items need descriptions and positive amounts with at most two decimal places."}, status=400)
        if FeeSchedule.objects.filter(school=user.school, term=term, class_group=class_group, name=name).exists():
            return Response({"detail": "A fee schedule with this name already exists for this class and term."}, status=409)
        schedule = FeeSchedule.objects.create(school=user.school, academic_year=year, term=term, class_group=class_group,
                                              name=name, currency=currency, created_by=user)
        FeeScheduleItem.objects.bulk_create([FeeScheduleItem(schedule=schedule, description=d, amount=a) for d, a in parsed])
        record_audit_event(action="fees.schedule.created", actor=user, school=user.school, target=schedule, request=request)
        return Response({"id": schedule.id, "name": schedule.name}, status=201)


class FeeInvoiceView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        user = request.user
        qs = LearnerFeeInvoice.objects.filter(school_id=user.school_id).select_related("student", "class_group", "term", "academic_year").prefetch_related("items", "payments")
        if _finance(user):
            pass
        elif user.role == "student":
            qs = qs.filter(student=user)
        elif user.role == "parent":
            linked = ParentStudentLink.objects.filter(school_id=user.school_id, parent=user).values_list("student_id", flat=True)
            qs = qs.filter(student_id__in=linked)
        else:
            return Response({"detail": "Learner fee invoices are not available to this role."}, status=403)
        rows = [_invoice_payload(item, include_student=_finance(user)) for item in qs[:250]]
        return Response({"invoices": rows})

    @transaction.atomic
    def post(self, request):
        user = request.user
        if user.role != "school_admin":
            return Response({"detail": "Only school administrators can generate learner invoices."}, status=403)
        try:
            schedule = FeeSchedule.objects.select_for_update().prefetch_related("items").get(pk=int(request.data["schedule"]), school=user.school, is_active=True)
        except (KeyError, ValueError, TypeError, FeeSchedule.DoesNotExist):
            return Response({"detail": "An active fee schedule belonging to your school is required."}, status=400)
        due_at = request.data.get("due_at")
        if due_at:
            due_at = parse_date(str(due_at))
            if due_at is None:
                return Response({"detail": "due_at must use YYYY-MM-DD."}, status=400)
        enrolments = Enrollment.objects.filter(school=user.school, class_group=schedule.class_group, status=Enrollment.Status.ACTIVE).select_related("student")
        created, existing = 0, 0
        for enrolment in enrolments:
            if LearnerFeeInvoice.objects.filter(student=enrolment.student, term=schedule.term).exists():
                existing += 1
                continue
            total = sum((item.amount for item in schedule.items.all()), Decimal("0.00"))
            if total <= 0:
                return Response({"detail": "Fee schedule total must be greater than zero."}, status=400)
            invoice = LearnerFeeInvoice.objects.create(
                school=user.school, schedule=schedule, student=enrolment.student, class_group=schedule.class_group,
                academic_year=schedule.academic_year, term=schedule.term,
                number=f"ZFE-{timezone.now():%Y%m%d}-{uuid4().hex[:8].upper()}",
                currency=schedule.currency, total=total, due_at=due_at, created_by=user,
            )
            LearnerFeeInvoiceItem.objects.bulk_create([LearnerFeeInvoiceItem(invoice=invoice, description=item.description, amount=item.amount) for item in schedule.items.all()])
            created += 1
        record_audit_event(action="fees.invoices.generated", actor=user, school=user.school, target=schedule,
                           metadata={"created": created, "existing": existing}, request=request)
        return Response({"created": created, "already_invoiced": existing}, status=201)


class LearnerFeePaymentView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    @transaction.atomic
    def post(self, request, invoice_id):
        user = request.user
        invoice = LearnerFeeInvoice.objects.select_for_update().filter(pk=invoice_id, school_id=user.school_id).first()
        if not invoice:
            return Response({"detail": "Invoice not found."}, status=404)
        linked = user.role == "parent" and ParentStudentLink.objects.filter(school_id=user.school_id, parent=user, student=invoice.student).exists()
        if user.role not in ("student", "parent") or not (user.role == "student" and invoice.student_id == user.id or linked):
            return Response({"detail": "Only the learner or a linked parent can submit payment."}, status=403)
        if invoice.status in (LearnerFeeInvoice.Status.PAID, LearnerFeeInvoice.Status.VOID):
            return Response({"detail": "This invoice does not accept further payments."}, status=409)
        reference = str(request.data.get("provider_reference", "")).strip()
        provider = str(request.data.get("provider", "ecocash")).strip().lower()
        try:
            amount = Decimal(str(request.data.get("amount", "")))
            if not reference or len(reference) > 120 or provider not in ("ecocash", "bank", "cash") or not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -2:
                raise ValueError
        except (ValueError, TypeError, InvalidOperation):
            return Response({"detail": "Provide a valid payment method, unique reference and positive amount (maximum two decimal places)."}, status=400)
        paid = invoice.payments.filter(status=LearnerFeePayment.Status.VERIFIED).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        pending = invoice.payments.filter(status=LearnerFeePayment.Status.PENDING).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        if amount > invoice.total - paid - pending:
            return Response({"detail": "This payment exceeds the remaining invoice balance after pending submissions."}, status=409)
        try:
            with transaction.atomic():
                payment = LearnerFeePayment.objects.create(invoice=invoice, submitted_by=user, provider=provider,
                                                           provider_reference=reference, amount=amount, currency=invoice.currency)
        except IntegrityError:
            return Response({"detail": "This payment reference has already been submitted."}, status=409)
        record_audit_event(action="fees.payment.submitted", actor=user, school=user.school, target=payment, request=request)
        return Response({"id": payment.id, "status": payment.status}, status=201)


class FeePaymentReviewView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        if not _finance(request.user):
            return Response({"detail": "School finance access is required."}, status=403)
        payments = LearnerFeePayment.objects.filter(invoice__school_id=request.user.school_id, status=LearnerFeePayment.Status.PENDING).select_related("invoice", "invoice__student", "submitted_by").order_by("created_at")
        return Response([{"id": p.id, "invoice_number": p.invoice.number, "learner": p.invoice.student.get_full_name() or p.invoice.student.username,
                         "provider": p.provider, "reference": p.provider_reference, "amount": _money(p.amount), "currency": p.currency,
                         "submitted_by": p.submitted_by.username, "submitted_at": p.created_at} for p in payments[:300]])

    @transaction.atomic
    def post(self, request, payment_id):
        user = request.user
        if not _finance(user):
            return Response({"detail": "School finance access is required."}, status=403)
        decision = str(request.data.get("decision", "")).lower()
        if decision not in ("verify", "reject"):
            return Response({"detail": "Decision must be verify or reject."}, status=400)
        try:
            payment = LearnerFeePayment.objects.select_for_update().select_related("invoice").get(pk=payment_id, invoice__school_id=user.school_id)
            invoice = LearnerFeeInvoice.objects.select_for_update().get(pk=payment.invoice_id)
        except LearnerFeePayment.DoesNotExist:
            return Response({"detail": "Payment submission not found."}, status=404)
        if payment.status != LearnerFeePayment.Status.PENDING:
            return Response({"detail": "This payment has already been reviewed."}, status=409)
        now = timezone.now()
        if decision == "verify":
            verified_total = invoice.payments.filter(status=LearnerFeePayment.Status.VERIFIED).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
            if payment.amount + verified_total > invoice.total:
                return Response({"detail": "Verifying this payment would exceed the invoice total."}, status=409)
            payment.status = LearnerFeePayment.Status.VERIFIED
            payment.reviewed_by = user
            payment.reviewed_at = now
            payment.save(update_fields=["status", "reviewed_by", "reviewed_at"])
            new_paid = verified_total + payment.amount
            invoice.status = LearnerFeeInvoice.Status.PAID if new_paid == invoice.total else LearnerFeeInvoice.Status.PARTIAL
            invoice.save(update_fields=["status"])
            cash_reference = f"FEE-PAY-{payment.id}"
            SchoolCashbookEntry.objects.create(
                school=user.school, direction=SchoolCashbookEntry.Direction.INCOME, category="Learner fees",
                amount=payment.amount, currency=payment.currency, transaction_date=now.date(),
                reference=cash_reference, description=f"Verified learner fee payment {payment.provider_reference} for {invoice.number}",
                recorded_by=user,
            )
        else:
            payment.status = LearnerFeePayment.Status.REJECTED
            payment.reviewed_by = user
            payment.reviewed_at = now
            payment.save(update_fields=["status", "reviewed_by", "reviewed_at"])
        record_audit_event(action="fees.payment.verified" if decision == "verify" else "fees.payment.rejected", actor=user, school=user.school, target=payment,
                           metadata={"invoice": invoice.number, "amount": _money(payment.amount), "currency": payment.currency}, request=request)
        return Response({"status": payment.status, "invoice_status": invoice.status})


class FeeReportView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        user = request.user
        if not _finance(user):
            return Response({"detail": "School finance access is required."}, status=403)
        invoices = LearnerFeeInvoice.objects.filter(school_id=user.school_id).select_related("student", "class_group", "term").prefetch_related("payments")
        rows = []
        for invoice in invoices[:1000]:
            paid = invoice.payments.filter(status=LearnerFeePayment.Status.VERIFIED).aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
            rows.append({"invoice": invoice.number, "learner": invoice.student.get_full_name() or invoice.student.username,
                         "class": invoice.class_group.name, "term": invoice.term.name, "currency": invoice.currency,
                         "total": _money(invoice.total), "paid": _money(paid), "balance": _money(max(Decimal("0"), invoice.total-paid)),
                         "status": invoice.status, "due_at": invoice.due_at})
        summaries = {}
        for row in rows:
            bucket = summaries.setdefault(row["currency"], {"currency": row["currency"], "invoiced": Decimal("0.00"), "received": Decimal("0.00"), "outstanding": Decimal("0.00"), "invoice_count": 0})
            bucket["invoiced"] += Decimal(row["total"])
            bucket["received"] += Decimal(row["paid"])
            bucket["outstanding"] += Decimal(row["balance"])
            bucket["invoice_count"] += 1
        for bucket in summaries.values():
            for key in ("invoiced", "received", "outstanding"):
                bucket[key] = _money(bucket[key])
        return Response({"invoices": rows, "count": len(rows), "currency_summaries": list(summaries.values())})


class LearnerFeeReceiptView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request, invoice_id):
        user = request.user
        invoice = LearnerFeeInvoice.objects.filter(pk=invoice_id, school_id=user.school_id).select_related("school", "student", "term", "class_group").prefetch_related("payments").first()
        if not invoice:
            return Response({"detail": "Invoice not found."}, status=404)
        linked = user.role == "parent" and ParentStudentLink.objects.filter(school_id=user.school_id, parent=user, student=invoice.student).exists()
        if not (_finance(user) or user.role == "student" and invoice.student_id == user.id or linked):
            return Response({"detail": "Invoice not found."}, status=404)
        verified = invoice.payments.filter(status=LearnerFeePayment.Status.VERIFIED)
        if not verified.exists():
            return Response({"detail": "No verified payments are available for a receipt."}, status=409)
        rows = "".join(f"<tr><td>{escape(p.provider)}</td><td>{escape(p.provider_reference)}</td><td>{escape(p.currency)} {_money(p.amount)}</td><td>{escape(p.reviewed_at.isoformat() if p.reviewed_at else '')}</td></tr>" for p in verified)
        paid = verified.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        html = f"""<!doctype html><html><head><meta charset="utf-8"><title>Fee receipt {escape(invoice.number)}</title><style>body{{font:15px Arial;max-width:760px;margin:35px auto;color:#172033}}table{{width:100%;border-collapse:collapse}}td,th{{padding:10px;border-bottom:1px solid #ddd;text-align:left}}@media print{{button{{display:none}}}}</style></head><body><h1>{escape(invoice.school.name)}</h1><h2>School fee receipt</h2><p>Receipt for invoice {escape(invoice.number)}</p><p>Learner: {escape(invoice.student.get_full_name() or invoice.student.username)}</p><p>Class: {escape(invoice.class_group.name)} · {escape(invoice.term.name)}</p><p>Paid: {escape(invoice.currency)} {_money(paid)}</p><table><thead><tr><th>Method</th><th>Reference</th><th>Amount</th><th>Verified</th></tr></thead><tbody>{rows}</tbody></table><button onclick="window.print()">Print / Save as PDF</button></body></html>"""
        response = HttpResponse(html, content_type="text/html; charset=utf-8")
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response
