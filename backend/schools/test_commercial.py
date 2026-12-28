from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from schools.models import School
from schools.commercial_models import SubscriptionPlan, SchoolSubscription, SchoolInvoice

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
