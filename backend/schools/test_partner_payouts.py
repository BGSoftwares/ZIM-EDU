from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from accounts.models import User
from .models import School
from .partnership_models import PartnershipAgreement, RevenueAllocation
from .payout_models import PartnerPayout, PartnerPayoutEvent


class PartnerPayoutWorkflowTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Payout School", slug="payout-school", contact_email="payout@example.test", status=School.Status.APPROVED)
        self.platform = User.objects.create_superuser(username="payoutroot", email="payoutroot@example.test", password="Strong-payout-pass-123")
        self.second_admin = User.objects.create_superuser(username="payoutreviewer", email="payoutreviewer@example.test", password="Strong-payout-pass-123")
        self.school_admin = User.objects.create_user(username="payoutschooladmin", email="schooladmin@example.test", password="Strong-payout-pass-123", role=User.Role.SCHOOL_ADMIN, school=self.school)
        self.agreement = PartnershipAgreement.objects.create(school=self.school, partner_name="Community Partner", share_percentage=Decimal("20.00"), starts_at=timezone.now(), is_active=True)
        self.payment = self._payment_record()
        self.allocation = RevenueAllocation.objects.create(payment=self.payment, school=self.school, agreement=self.agreement, partner_name="Community Partner", currency="USD", gross_amount=Decimal("100.00"), partner_amount=Decimal("20.00"), platform_amount=Decimal("80.00"), created_by=self.platform)

    def _payment_record(self):
        from .commercial_models import SchoolInvoice, PaymentRecord
        invoice = SchoolInvoice.objects.create(school=self.school, number="PAYOUT-INV-001", currency="USD", subtotal=Decimal("100.00"), tax=Decimal("0.00"), total=Decimal("100.00"), status=SchoolInvoice.Status.PAID, paid_at=timezone.now())
        return PaymentRecord.objects.create(invoice=invoice, provider="ecocash", provider_reference="PAYOUT-PAY-001", amount=Decimal("100.00"), currency="USD", status=PaymentRecord.Status.SUCCEEDED, verified_at=timezone.now(), verified_by=self.platform)

    def request_payout(self, amount="12.00"):
        self.client.force_authenticate(self.platform)
        return self.client.post("/api/schools/billing/partner-payouts/", {
            "partner_name": "Community Partner", "currency": "USD", "amount": amount,
            "payout_method": "EcoCash", "destination_label": "Partner wallet ending 1234",
        }, format="json")

    def test_request_reserves_partner_balance_and_creates_audit_event(self):
        response = self.request_payout()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["payout"]["status"], "requested")
        self.assertEqual(PartnerPayoutEvent.objects.filter(payout_id=response.data["payout"]["id"], event_type="requested").count(), 1)
        self.client.force_authenticate(self.platform)
        report = self.client.get("/api/schools/billing/partner-payouts/").data
        self.assertEqual(report["balances"][0]["available"], "8.00")
        self.assertEqual(report["balances"][0]["reserved"], "12.00")

    def test_cannot_request_more_than_unreserved_balance(self):
        self.assertEqual(self.request_payout("21.00").status_code, 409)
        self.assertEqual(PartnerPayout.objects.count(), 0)

    def test_second_admin_must_approve_and_payout_requires_external_reference(self):
        response = self.request_payout()
        payout_id = response.data["payout"]["id"]
        self.client.force_authenticate(self.platform)
        self.assertEqual(self.client.post(f"/api/schools/billing/partner-payouts/{payout_id}/approve/").status_code, 409)
        self.client.force_authenticate(self.second_admin)
        approved = self.client.post(f"/api/schools/billing/partner-payouts/{payout_id}/approve/")
        self.assertEqual(approved.status_code, 200)
        missing_reference = self.client.post(f"/api/schools/billing/partner-payouts/{payout_id}/paid/", {}, format="json")
        self.assertEqual(missing_reference.status_code, 400)
        paid = self.client.post(f"/api/schools/billing/partner-payouts/{payout_id}/paid/", {"payment_reference": "ECO-OUT-9981"}, format="json")
        self.assertEqual(paid.status_code, 409)
        self.client.force_authenticate(self.platform)
        completed = self.client.post(f"/api/schools/billing/partner-payouts/{payout_id}/paid/", {"payment_reference": "ECO-OUT-9981"}, format="json")
        self.assertEqual(completed.status_code, 200)
        self.assertEqual(completed.data["payout"]["status"], "paid")
        self.assertEqual(PartnerPayoutEvent.objects.filter(payout_id=payout_id).count(), 3)

    def test_rejected_request_releases_reserved_balance(self):
        response = self.request_payout("10.00")
        payout_id = response.data["payout"]["id"]
        self.client.force_authenticate(self.second_admin)
        rejected = self.client.post(f"/api/schools/billing/partner-payouts/{payout_id}/reject/", {"reason": "Incorrect destination details."}, format="json")
        self.assertEqual(rejected.status_code, 200)
        self.client.force_authenticate(self.platform)
        balance = self.client.get("/api/schools/billing/partner-payouts/").data["balances"][0]
        self.assertEqual(balance["available"], "20.00")
        self.assertEqual(balance["reserved"], "0.00")

    def test_school_admin_cannot_view_or_create_payouts(self):
        self.client.force_authenticate(self.school_admin)
        self.assertEqual(self.client.get("/api/schools/billing/partner-payouts/").status_code, 403)
        self.assertEqual(self.client.post("/api/schools/billing/partner-payouts/", {"partner_name": "Community Partner", "currency": "USD", "amount": "1.00", "payout_method": "EcoCash"}, format="json").status_code, 403)

    def test_statement_is_csv_and_platform_only(self):
        self.request_payout("5.00")
        self.client.force_authenticate(self.platform)
        response = self.client.get("/api/schools/billing/partner-payouts/statement/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.client.force_authenticate(self.school_admin)
        self.assertEqual(self.client.get("/api/schools/billing/partner-payouts/statement/").status_code, 403)

    def test_payout_audit_events_are_immutable(self):
        payout = PartnerPayout.objects.create(partner_name="Community Partner", currency="USD", amount=Decimal("1.00"), payout_method="EcoCash", requested_by=self.platform)
        event = PartnerPayoutEvent.objects.create(payout=payout, event_type="requested", performed_by=self.platform)
        event.note = "Changed"
        with self.assertRaises(ValueError):
            event.save()
        with self.assertRaises(ValueError):
            event.delete()
