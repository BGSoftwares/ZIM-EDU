from datetime import timedelta
from decimal import Decimal
from django.utils import timezone

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from schools.models import School
from schools.commercial_models import SubscriptionPlan, SchoolSubscription, SchoolInvoice, PaymentRecord

User = get_user_model()


class CommercialOperationsApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(
            name="Billing Test School", slug="billing-test-school",
            contact_email="billing@example.test", status=School.Status.APPROVED,
        )
        self.other_school = School.objects.create(
            name="Other Billing School", slug="other-billing-school",
            contact_email="other@example.test", status=School.Status.APPROVED,
        )
        self.plan = SubscriptionPlan.objects.create(
            code="starter", name="Starter", currency="USD",
            price=Decimal("15.00"), billing_interval="monthly",
            max_students=100, features=["assessments", "resources"],
        )
        self.school_admin = User.objects.create_user(
            username="billingadmin", email="billingadmin@example.test",
            password="Strong-school-pass-123", role=User.Role.SCHOOL_ADMIN,
            school=self.school,
        )
        self.platform_admin = User.objects.create_superuser(
            username="billingroot", email="billingroot@example.test",
            password="Strong-platform-pass-123",
        )

    def test_active_plans_are_available_to_authenticated_school_members(self):
        self.client.force_authenticate(self.school_admin)
        response = self.client.get("/api/schools/billing/plans/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["code"], "starter")

    def test_school_admin_cannot_create_or_change_plans(self):
        self.client.force_authenticate(self.school_admin)
        response = self.client.post("/api/schools/billing/plans/", {
            "code": "premium", "name": "Premium", "currency": "USD",
            "price": "50.00", "billing_interval": "monthly",
        }, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(SubscriptionPlan.objects.filter(code="premium").exists())

    def test_platform_admin_assigns_one_current_subscription(self):
        self.client.force_authenticate(self.platform_admin)
        payload = {"school": str(self.school.pk), "plan": self.plan.pk}
        response = self.client.post("/api/schools/billing/subscriptions/", payload, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(SchoolSubscription.objects.filter(school=self.school).count(), 1)
        conflict = self.client.post("/api/schools/billing/subscriptions/", payload, format="json")
        self.assertEqual(conflict.status_code, 409)

    def test_school_admin_sees_only_own_subscription(self):
        own = SchoolSubscription.objects.create(
            school=self.school, plan=self.plan, status=SchoolSubscription.Status.ACTIVE,
        )
        SchoolSubscription.objects.create(
            school=self.other_school, plan=self.plan, status=SchoolSubscription.Status.ACTIVE,
        )
        self.client.force_authenticate(self.school_admin)
        response = self.client.get("/api/schools/billing/subscriptions/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.data], [own.id])

    def test_platform_admin_issues_invoice_and_calculates_total_server_side(self):
        self.client.force_authenticate(self.platform_admin)
        response = self.client.post("/api/schools/billing/invoices/", {
            "school": str(self.school.pk), "subtotal": "20.00", "tax": "3.00",
            "currency": "USD",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        invoice = SchoolInvoice.objects.get()
        self.assertEqual(invoice.total, Decimal("23.00"))
        self.assertEqual(invoice.status, SchoolInvoice.Status.ISSUED)
        self.assertTrue(invoice.number.startswith("ZEDU-"))

    def test_school_admin_cannot_issue_invoices(self):
        self.client.force_authenticate(self.school_admin)
        response = self.client.post("/api/schools/billing/invoices/", {
            "school": str(self.school.pk), "subtotal": "10.00",
        }, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(SchoolInvoice.objects.count(), 0)


    @override_settings(BILLING_ENFORCEMENT_ENABLED=True)
    def test_entitlements_report_subscription_required_when_enforcement_is_enabled(self):
        self.client.force_authenticate(self.school_admin)
        response = self.client.get("/api/schools/billing/entitlements/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["enforcement_enabled"])
        self.assertEqual(response.data["subscription_status"], "required")

    @override_settings(BILLING_ENFORCEMENT_ENABLED=True)
    def test_resource_and_assessment_creation_require_an_entitled_subscription(self):
        self.client.force_authenticate(self.school_admin)
        response = self.client.post("/api/schools/resources/", {}, format="multipart")
        self.assertEqual(response.status_code, 402)
        self.assertEqual(response.data["code"], "subscription_required")

    @override_settings(BILLING_ENFORCEMENT_ENABLED=True)
    def test_feature_not_in_plan_is_blocked(self):
        self.plan.features = ["resources"]
        self.plan.save(update_fields=["features"])
        SchoolSubscription.objects.create(
            school=self.school, plan=self.plan, status=SchoolSubscription.Status.ACTIVE,
        )
        self.client.force_authenticate(self.school_admin)
        response = self.client.post("/api/schools/assessments/", {}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "feature_not_in_plan")

    def test_receipt_requires_paid_invoice_and_verified_payment(self):
        invoice = SchoolInvoice.objects.create(
            school=self.school, number="ZEDU-RECEIPT-001", currency="USD",
            subtotal=Decimal("15.00"), tax=Decimal("0.00"), total=Decimal("15.00"),
            status=SchoolInvoice.Status.PAID,
        )
        self.client.force_authenticate(self.school_admin)
        response = self.client.get(f"/api/schools/billing/invoices/{invoice.id}/receipt/")
        self.assertEqual(response.status_code, 409)
        PaymentRecord.objects.create(
            invoice=invoice, provider="test-provider", provider_reference="verified-ref-001",
            amount=Decimal("15.00"), currency="USD", status=PaymentRecord.Status.SUCCEEDED,
            verified_at=timezone.now(),
        )
        response = self.client.get(f"/api/schools/billing/invoices/{invoice.id}/receipt/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Official payment receipt", response.content.decode())
        self.assertEqual(response["Cache-Control"], "private, no-store")

    def test_receipt_cannot_be_viewed_by_another_school(self):
        invoice = SchoolInvoice.objects.create(
            school=self.other_school, number="ZEDU-RECEIPT-002", currency="USD",
            subtotal=Decimal("15.00"), tax=Decimal("0.00"), total=Decimal("15.00"),
            status=SchoolInvoice.Status.PAID,
        )
        self.client.force_authenticate(self.school_admin)
        response = self.client.get(f"/api/schools/billing/invoices/{invoice.id}/receipt/")
        self.assertEqual(response.status_code, 404)


    @override_settings(BILLING_ENFORCEMENT_ENABLED=True)
    def test_learner_cap_blocks_new_student_accounts(self):
        self.plan.max_students = 1
        self.plan.features = ["students"]
        self.plan.save(update_fields=["max_students", "features"])
        SchoolSubscription.objects.create(
            school=self.school, plan=self.plan, status=SchoolSubscription.Status.ACTIVE,
        )
        User.objects.create_user(
            username="existinglearner", email="learner@example.test",
            password="Strong-learner-pass-123", role=User.Role.STUDENT, school=self.school,
        )
        self.client.force_authenticate(self.school_admin)
        response = self.client.post("/api/schools/members/", {
            "username": "newlearner", "email": "newlearner@example.test",
            "password": "Strong-newlearner-pass-123", "role": "student",
            "first_name": "New", "last_name": "Learner",
        }, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["code"], "learner_limit_reached")

    def test_only_school_admin_can_view_payment_receipts(self):
        invoice = SchoolInvoice.objects.create(
            school=self.school, number="ZEDU-RECEIPT-003", currency="USD",
            subtotal=Decimal("15.00"), tax=Decimal("0.00"), total=Decimal("15.00"),
            status=SchoolInvoice.Status.PAID,
        )
        teacher = User.objects.create_user(
            username="billingteacher", email="billingteacher@example.test",
            password="Strong-teacher-pass-123", role=User.Role.TEACHER, school=self.school,
        )
        self.client.force_authenticate(teacher)
        response = self.client.get(f"/api/schools/billing/invoices/{invoice.id}/receipt/")
        self.assertEqual(response.status_code, 403)


    def test_school_admin_submits_ecocash_reference_without_marking_invoice_paid(self):
        invoice = SchoolInvoice.objects.create(
            school=self.school, number="ZEDU-EC-001", currency="USD",
            subtotal=Decimal("25.00"), tax=Decimal("0.00"), total=Decimal("25.00"),
            status=SchoolInvoice.Status.ISSUED,
        )
        self.client.force_authenticate(self.school_admin)
        response = self.client.post(
            f"/api/schools/billing/invoices/{invoice.id}/payments/",
            {"provider_reference": "EC123456789"}, format="json",
        )
        self.assertEqual(response.status_code, 201)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, SchoolInvoice.Status.ISSUED)
        payment = PaymentRecord.objects.get()
        self.assertEqual(payment.status, PaymentRecord.Status.PENDING)
        self.assertEqual(payment.amount, invoice.total)
        self.assertEqual(payment.provider, "ecocash")

    def test_platform_admin_verifies_ecocash_and_marks_invoice_paid(self):
        invoice = SchoolInvoice.objects.create(
            school=self.school, number="ZEDU-EC-002", currency="USD",
            subtotal=Decimal("25.00"), tax=Decimal("0.00"), total=Decimal("25.00"),
            status=SchoolInvoice.Status.ISSUED,
        )
        payment = PaymentRecord.objects.create(
            invoice=invoice, provider="ecocash", provider_reference="EC987654321",
            amount=invoice.total, currency=invoice.currency,
        )
        self.client.force_authenticate(self.platform_admin)
        response = self.client.post(
            f"/api/schools/billing/payments/{payment.id}/verify/",
            {"decision": "verify"}, format="json",
        )
        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        invoice.refresh_from_db()
        self.assertEqual(payment.status, PaymentRecord.Status.SUCCEEDED)
        self.assertEqual(payment.verified_by, self.platform_admin)
        self.assertEqual(invoice.status, SchoolInvoice.Status.PAID)
        self.assertIsNotNone(invoice.paid_at)

    def test_school_admin_cannot_verify_payment_or_submit_duplicate_reference(self):
        invoice = SchoolInvoice.objects.create(
            school=self.school, number="ZEDU-EC-003", currency="USD",
            subtotal=Decimal("25.00"), tax=Decimal("0.00"), total=Decimal("25.00"),
            status=SchoolInvoice.Status.ISSUED,
        )
        payment = PaymentRecord.objects.create(
            invoice=invoice, provider="ecocash", provider_reference="EC111222333",
            amount=invoice.total, currency=invoice.currency,
        )
        self.client.force_authenticate(self.school_admin)
        forbidden = self.client.post(
            f"/api/schools/billing/payments/{payment.id}/verify/",
            {"decision": "verify"}, format="json",
        )
        self.assertEqual(forbidden.status_code, 403)
        duplicate = self.client.post(
            f"/api/schools/billing/invoices/{invoice.id}/payments/",
            {"provider_reference": "EC111222333"}, format="json",
        )
        self.assertEqual(duplicate.status_code, 409)

    def test_ecocash_instructions_return_configured_receiver_number(self):
        self.client.force_authenticate(self.school_admin)
        response = self.client.get("/api/schools/billing/ecocash/instructions/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["receiver_number"], "0784654328")


    def test_only_one_pending_payment_can_be_submitted_for_an_invoice(self):
        invoice = SchoolInvoice.objects.create(
            school=self.school, number="ZEDU-EC-004", currency="USD",
            subtotal=Decimal("25.00"), tax=Decimal("0.00"), total=Decimal("25.00"),
            status=SchoolInvoice.Status.ISSUED,
        )
        PaymentRecord.objects.create(
            invoice=invoice, provider="ecocash", provider_reference="EC444555666",
            amount=invoice.total, currency=invoice.currency,
        )
        self.client.force_authenticate(self.school_admin)
        response = self.client.post(
            f"/api/schools/billing/invoices/{invoice.id}/payments/",
            {"provider_reference": "EC777888999"}, format="json",
        )
        self.assertEqual(response.status_code, 409)

    def test_rejected_payment_does_not_mark_invoice_paid(self):
        invoice = SchoolInvoice.objects.create(
            school=self.school, number="ZEDU-EC-005", currency="USD",
            subtotal=Decimal("25.00"), tax=Decimal("0.00"), total=Decimal("25.00"),
            status=SchoolInvoice.Status.ISSUED,
        )
        payment = PaymentRecord.objects.create(
            invoice=invoice, provider="ecocash", provider_reference="EC000111222",
            amount=invoice.total, currency=invoice.currency,
        )
        self.client.force_authenticate(self.platform_admin)
        response = self.client.post(
            f"/api/schools/billing/payments/{payment.id}/verify/",
            {"decision": "reject"}, format="json",
        )
        self.assertEqual(response.status_code, 200)
        payment.refresh_from_db()
        invoice.refresh_from_db()
        self.assertEqual(payment.status, PaymentRecord.Status.FAILED)
        self.assertEqual(invoice.status, SchoolInvoice.Status.ISSUED)
        self.assertIsNone(invoice.paid_at)


    def test_platform_admin_can_list_pending_ecocash_payments_for_review(self):
        invoice = SchoolInvoice.objects.create(
            school=self.school, number="ZEDU-EC-QUEUE", currency="USD",
            subtotal=Decimal("19.00"), tax=Decimal("0.00"), total=Decimal("19.00"),
            status=SchoolInvoice.Status.ISSUED,
        )
        PaymentRecord.objects.create(
            invoice=invoice, provider="ecocash", provider_reference="ECQ123456",
            amount=invoice.total, currency=invoice.currency,
        )
        self.client.force_authenticate(self.platform_admin)
        response = self.client.get("/api/schools/billing/payments/pending/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["school_name"], self.school.name)
        self.assertEqual(response.data[0]["provider_reference"], "ECQ123456")

    def test_platform_admin_cannot_assign_subscription_to_unapproved_school(self):
        pending = School.objects.create(
            name="Pending Billing School", slug="pending-billing-school",
            contact_email="pending@example.test",
        )
        self.client.force_authenticate(self.platform_admin)
        response = self.client.post("/api/schools/billing/subscriptions/", {
            "school": str(pending.pk), "plan": self.plan.pk,
        }, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(SchoolSubscription.objects.count(), 0)


    def test_finance_report_reconciles_invoice_and_verified_payment_totals(self):
        paid = SchoolInvoice.objects.create(
            school=self.school, number="ZEDU-FIN-PAID", currency="USD",
            subtotal=Decimal("20.00"), tax=Decimal("0.00"), total=Decimal("20.00"),
            status=SchoolInvoice.Status.PAID, paid_at=timezone.now(),
        )
        issued = SchoolInvoice.objects.create(
            school=self.school, number="ZEDU-FIN-OPEN", currency="USD",
            subtotal=Decimal("15.00"), tax=Decimal("0.00"), total=Decimal("15.00"),
            status=SchoolInvoice.Status.ISSUED,
        )
        PaymentRecord.objects.create(
            invoice=paid, provider="ecocash", provider_reference="FIN-PAID-001",
            amount=Decimal("20.00"), currency="USD",
            status=PaymentRecord.Status.SUCCEEDED, verified_at=timezone.now(),
            verified_by=self.platform_admin,
        )
        PaymentRecord.objects.create(
            invoice=issued, provider="ecocash", provider_reference="FIN-PENDING-001",
            amount=Decimal("15.00"), currency="USD",
            status=PaymentRecord.Status.PENDING,
        )
        self.client.force_authenticate(self.platform_admin)
        response = self.client.get("/api/schools/billing/reports/finance/")
        self.assertEqual(response.status_code, 200)
        summary = response.data["currency_summaries"][0]
        self.assertEqual(summary["currency"], "USD")
        self.assertEqual(summary["invoice_count"], 2)
        self.assertEqual(summary["paid_total"], "20.00")
        self.assertEqual(summary["outstanding_total"], "15.00")
        self.assertEqual(summary["received_total"], "20.00")
        self.assertEqual(summary["pending_payment_total"], "15.00")
        self.assertEqual(len(response.data["recent_payments"]), 2)
        verified_payment = next(row for row in response.data["recent_payments"] if row["provider_reference"] == "FIN-PAID-001")
        self.assertEqual(verified_payment["verified_by"], "billingroot")
        self.assertEqual(response.data["outstanding_invoices"][0]["number"], "ZEDU-FIN-OPEN")

    def test_school_finance_report_is_limited_to_own_school(self):
        own = SchoolInvoice.objects.create(
            school=self.school, number="ZEDU-FIN-OWN", currency="USD",
            subtotal=Decimal("12.00"), tax=Decimal("0.00"), total=Decimal("12.00"),
            status=SchoolInvoice.Status.ISSUED,
        )
        SchoolInvoice.objects.create(
            school=self.other_school, number="ZEDU-FIN-OTHER", currency="USD",
            subtotal=Decimal("99.00"), tax=Decimal("0.00"), total=Decimal("99.00"),
            status=SchoolInvoice.Status.ISSUED,
        )
        self.client.force_authenticate(self.school_admin)
        response = self.client.get("/api/schools/billing/reports/finance/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["currency_summaries"][0]["outstanding_total"], "12.00")
        self.assertEqual([row["number"] for row in response.data["outstanding_invoices"]], [own.number])

    def test_non_school_and_non_platform_users_cannot_view_finance_report(self):
        teacher = User.objects.create_user(
            username="financeteacher", email="financeteacher@example.test",
            password="Strong-teacher-pass-123", role=User.Role.TEACHER,
            school=self.school,
        )
        self.client.force_authenticate(teacher)
        response = self.client.get("/api/schools/billing/reports/finance/")
        self.assertEqual(response.status_code, 403)

    def test_finance_report_rejects_invalid_date_range(self):
        self.client.force_authenticate(self.platform_admin)
        response = self.client.get("/api/schools/billing/reports/finance/?from=2026-13-01")
        self.assertEqual(response.status_code, 400)
        response = self.client.get("/api/schools/billing/reports/finance/?from=2026-12-20&to=2026-12-01")
        self.assertEqual(response.status_code, 400)

    def test_platform_admin_can_monitor_expiring_subscriptions(self):
        expiring = SchoolSubscription.objects.create(
            school=self.school, plan=self.plan, status=SchoolSubscription.Status.ACTIVE,
            starts_at=timezone.now() - timedelta(days=20),
            ends_at=timezone.now() + timedelta(days=5),
        )
        SchoolSubscription.objects.create(
            school=self.other_school, plan=self.plan, status=SchoolSubscription.Status.ACTIVE,
            starts_at=timezone.now() - timezone.timedelta(days=20),
            ends_at=timezone.now() + timedelta(days=10),
        )
        self.client.force_authenticate(self.platform_admin)
        response = self.client.get("/api/schools/billing/subscriptions/renewal-watch/?days=7")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.data["subscriptions"]], [expiring.id])
        self.assertEqual(response.data["subscriptions"][0]["days_remaining"], 5)

    def test_school_admin_cannot_access_platform_renewal_watchlist(self):
        self.client.force_authenticate(self.school_admin)
        response = self.client.get("/api/schools/billing/subscriptions/renewal-watch/")
        self.assertEqual(response.status_code, 403)


    def test_school_admin_cannot_override_billing_tenant_with_query_parameters(self):
        own = SchoolSubscription.objects.create(
            school=self.school, plan=self.plan, status=SchoolSubscription.Status.ACTIVE,
        )
        SchoolSubscription.objects.create(
            school=self.other_school, plan=self.plan, status=SchoolSubscription.Status.ACTIVE,
        )
        own_invoice = SchoolInvoice.objects.create(
            school=self.school, number="ZEDU-TENANT-OWN", currency="USD",
            subtotal=Decimal("10.00"), tax=Decimal("0.00"), total=Decimal("10.00"),
            status=SchoolInvoice.Status.ISSUED,
        )
        SchoolInvoice.objects.create(
            school=self.other_school, number="ZEDU-TENANT-OTHER", currency="USD",
            subtotal=Decimal("20.00"), tax=Decimal("0.00"), total=Decimal("20.00"),
            status=SchoolInvoice.Status.ISSUED,
        )
        self.client.force_authenticate(self.school_admin)

        subscriptions = self.client.get(
            f"/api/schools/billing/subscriptions/?school={self.other_school.pk}"
        )
        self.assertEqual(subscriptions.status_code, 200)
        self.assertEqual([row["id"] for row in subscriptions.data], [own.id])

        invoices = self.client.get(
            f"/api/schools/billing/invoices/?school={self.other_school.pk}"
        )
        self.assertEqual(invoices.status_code, 200)
        self.assertEqual([row["id"] for row in invoices.data], [own_invoice.id])

    def test_school_admin_cannot_submit_payment_against_another_schools_invoice(self):
        foreign_invoice = SchoolInvoice.objects.create(
            school=self.other_school, number="ZEDU-TENANT-FOREIGN-PAY", currency="USD",
            subtotal=Decimal("30.00"), tax=Decimal("0.00"), total=Decimal("30.00"),
            status=SchoolInvoice.Status.ISSUED,
        )
        self.client.force_authenticate(self.school_admin)
        response = self.client.post(
            f"/api/schools/billing/invoices/{foreign_invoice.id}/payments/",
            {"provider_reference": "FOREIGN-INVOICE-ATTEMPT"},
            format="json",
        )
        self.assertEqual(response.status_code, 404)
        self.assertFalse(PaymentRecord.objects.filter(
            provider_reference="FOREIGN-INVOICE-ATTEMPT"
        ).exists())
