from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import User
from .models import School
from .commercial_models import SchoolInvoice, PaymentRecord
from .partnership_models import PartnershipAgreement, RevenueAllocation


class PartnershipLedgerTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Ledger School", slug="ledger-school", contact_email="ledger@example.test", status=School.Status.APPROVED)
        self.other_school = School.objects.create(name="Other Ledger School", slug="other-ledger-school", contact_email="other-ledger@example.test", status=School.Status.APPROVED)
        self.admin = User.objects.create_user(username="ledgeradmin", email="ledgeradmin@example.test", password="Strong-ledger-pass-123", role=User.Role.SCHOOL_ADMIN, school=self.school)
        self.other_admin = User.objects.create_user(username="otherledgeradmin", email="otherledgeradmin@example.test", password="Strong-ledger-pass-123", role=User.Role.SCHOOL_ADMIN, school=self.other_school)
        self.platform = User.objects.create_superuser(username="ledgerroot", email="ledgerroot@example.test", password="Strong-ledger-pass-123")
        self.invoice = SchoolInvoice.objects.create(school=self.school, number="LEDGER-INV-001", currency="USD", subtotal=Decimal("100.00"), tax=Decimal("0.00"), total=Decimal("100.00"), status=SchoolInvoice.Status.PAID, paid_at=timezone.now())
        self.payment = PaymentRecord.objects.create(invoice=self.invoice, provider="ecocash", provider_reference="LEDGER-PAY-001", amount=Decimal("100.00"), currency="USD", status=PaymentRecord.Status.SUCCEEDED, verified_at=timezone.now(), verified_by=self.platform)

    def agreement(self, school=None, **kwargs):
        defaults = dict(partner_name="Community Partner", share_percentage=Decimal("12.50"), starts_at=timezone.now()-timedelta(days=1), is_active=True)
        defaults.update(kwargs)
        return PartnershipAgreement.objects.create(school=school or self.school, **defaults)

    def test_platform_admin_creates_explicit_agreement(self):
        self.client.force_authenticate(self.platform)
        response = self.client.post("/api/schools/billing/partnerships/agreements/", {
            "school": str(self.school.pk), "partner_name": "Community Partner",
            "share_percentage": "12.50", "starts_at": timezone.now().isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(PartnershipAgreement.objects.get().share_percentage, Decimal("12.50"))

    def test_allocation_reconciles_exactly_to_verified_payment(self):
        self.agreement()
        self.client.force_authenticate(self.platform)
        response = self.client.post("/api/schools/billing/partnerships/allocations/", {"payment_id": self.payment.id}, format="json")
        self.assertEqual(response.status_code, 201)
        row = response.data["allocation"]
        self.assertEqual(row["partner_amount"], "12.50")
        self.assertEqual(row["platform_amount"], "87.50")
        self.assertEqual(Decimal(row["partner_amount"]) + Decimal(row["platform_amount"]), Decimal(row["gross_amount"]))

    def test_pending_or_unverified_payment_cannot_be_allocated(self):
        self.agreement()
        self.payment.status = PaymentRecord.Status.PENDING
        self.payment.verified_at = None
        self.payment.save(update_fields=["status", "verified_at"])
        self.client.force_authenticate(self.platform)
        response = self.client.post("/api/schools/billing/partnerships/allocations/", {"payment_id": self.payment.id}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(RevenueAllocation.objects.count(), 0)

    def test_rejected_or_missing_agreement_cannot_allocate(self):
        self.client.force_authenticate(self.platform)
        response = self.client.post("/api/schools/billing/partnerships/allocations/", {"payment_id": self.payment.id}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(RevenueAllocation.objects.count(), 0)

    def test_duplicate_allocation_is_rejected(self):
        agreement = self.agreement()
        RevenueAllocation.objects.create(payment=self.payment, school=self.school, agreement=agreement, partner_name=agreement.partner_name, currency="USD", gross_amount=Decimal("100.00"), partner_amount=Decimal("12.50"), platform_amount=Decimal("87.50"), created_by=self.platform)
        self.client.force_authenticate(self.platform)
        response = self.client.post("/api/schools/billing/partnerships/allocations/", {"payment_id": self.payment.id}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(RevenueAllocation.objects.count(), 1)

    def test_school_admin_can_only_read_own_ledger(self):
        own_agreement = self.agreement()
        other_agreement = self.agreement(school=self.other_school)
        RevenueAllocation.objects.create(payment=self.payment, school=self.school, agreement=own_agreement, partner_name=own_agreement.partner_name, currency="USD", gross_amount=Decimal("100.00"), partner_amount=Decimal("12.50"), platform_amount=Decimal("87.50"))
        self.client.force_authenticate(self.admin)
        response = self.client.get("/api/schools/billing/partnerships/allocations/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["school_name"], self.school.name)
        self.client.force_authenticate(self.other_admin)
        self.assertEqual(self.client.get("/api/schools/billing/partnerships/allocations/").data, [])

    def test_school_admin_cannot_create_or_manage_partnership_agreements(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post("/api/schools/billing/partnerships/agreements/", {"school": str(self.school.pk), "partner_name": "Nope", "share_percentage": "20", "starts_at": timezone.now().isoformat()}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_ledger_records_are_immutable(self):
        agreement = self.agreement()
        row = RevenueAllocation.objects.create(payment=self.payment, school=self.school, agreement=agreement, partner_name=agreement.partner_name, currency="USD", gross_amount=Decimal("100.00"), partner_amount=Decimal("12.50"), platform_amount=Decimal("87.50"))
        row.partner_amount = Decimal("99.00")
        with self.assertRaises(ValueError):
            row.save()
        with self.assertRaises(ValueError):
            row.delete()

    def test_platform_admin_can_deactivate_agreement(self):
        agreement = self.agreement()
        self.client.force_authenticate(self.platform)
        response = self.client.post(f"/api/schools/billing/partnerships/agreements/{agreement.id}/deactivate/")
        self.assertEqual(response.status_code, 200)
        agreement.refresh_from_db()
        self.assertFalse(agreement.is_active)

    def test_school_admin_cannot_deactivate_agreement(self):
        agreement = self.agreement()
        self.client.force_authenticate(self.admin)
        response = self.client.post(f"/api/schools/billing/partnerships/agreements/{agreement.id}/deactivate/")
        self.assertEqual(response.status_code, 403)
        agreement.refresh_from_db()
        self.assertTrue(agreement.is_active)

    def test_invalid_partner_percentage_is_rejected(self):
        self.client.force_authenticate(self.platform)
        response = self.client.post("/api/schools/billing/partnerships/agreements/", {
            "school": str(self.school.pk), "partner_name": "Invalid Partner",
            "share_percentage": "100.01", "starts_at": timezone.now().isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(PartnershipAgreement.objects.count(), 0)
