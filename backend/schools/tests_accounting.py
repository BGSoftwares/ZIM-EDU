from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from .accounting_models import SchoolCashbookEntry
from .models import School


class SchoolCashbookTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Cashbook School", slug="cashbook-school", contact_email="cashbook@example.test", status=School.Status.APPROVED)
        self.other = School.objects.create(name="Other School", slug="other-cashbook-school", contact_email="other-cashbook@example.test", status=School.Status.APPROVED)
        self.admin = User.objects.create_user(username="cashbookadmin", email="cashbookadmin@example.test", password="Strong-pass-12345", role=User.Role.SCHOOL_ADMIN, school=self.school)
        self.finance = User.objects.create_user(username="cashbookfinance", email="cashbookfinance@example.test", password="Strong-pass-12345", role=User.Role.FINANCE_OFFICER, school=self.school)
        self.foreign = User.objects.create_user(username="foreigncashbook", email="foreigncashbook@example.test", password="Strong-pass-12345", role=User.Role.SCHOOL_ADMIN, school=self.other)
        self.platform = User.objects.create_superuser(username="cashbookplatform", email="platformcashbook@example.test", password="Strong-pass-12345")

    def payload(self, **overrides):
        data = {"direction": "income", "category": "Tuition", "amount": "125.50", "currency": "USD", "transaction_date": "2026-12-01", "reference": "RCPT-001", "description": "Term fees received"}
        data.update(overrides)
        return data

    def test_school_admin_can_record_and_list_school_entry(self):
        self.client.force_authenticate(self.admin)
        created = self.client.post("/api/schools/billing/cashbook/", self.payload(), format="json")
        self.assertEqual(created.status_code, 201)
        listed = self.client.get("/api/schools/billing/cashbook/")
        self.assertEqual(len(listed.data["entries"]), 1)
        self.assertEqual(listed.data["currency_summaries"][0]["income"], "125.50")

    def test_finance_officer_can_record_entries(self):
        self.client.force_authenticate(self.finance)
        response = self.client.post("/api/schools/billing/cashbook/", self.payload(reference="RCPT-002"), format="json")
        self.assertEqual(response.status_code, 201)

    def test_other_school_cannot_see_entries(self):
        self.client.force_authenticate(self.admin)
        self.client.post("/api/schools/billing/cashbook/", self.payload(), format="json")
        self.client.force_authenticate(self.foreign)
        self.assertEqual(self.client.get("/api/schools/billing/cashbook/").data["entries"], [])

    def test_student_cannot_access_school_cashbook(self):
        student = User.objects.create_user(username="cashbookstudent", email="studentcashbook@example.test", password="Strong-pass-12345", role=User.Role.STUDENT, school=self.school)
        self.client.force_authenticate(student)
        self.assertEqual(self.client.get("/api/schools/billing/cashbook/").status_code, 403)

    def test_platform_admin_can_read_but_not_write_school_cashbook(self):
        self.client.force_authenticate(self.platform)
        self.assertEqual(self.client.get("/api/schools/billing/cashbook/").status_code, 200)
        self.assertEqual(self.client.post("/api/schools/billing/cashbook/", self.payload(), format="json").status_code, 403)

    def test_duplicate_school_reference_is_rejected(self):
        self.client.force_authenticate(self.admin)
        self.client.post("/api/schools/billing/cashbook/", self.payload(), format="json")
        duplicate = self.client.post("/api/schools/billing/cashbook/", self.payload(), format="json")
        self.assertEqual(duplicate.status_code, 409)

    def test_reversal_must_match_amount_currency_and_opposite_direction(self):
        self.client.force_authenticate(self.admin)
        original = self.client.post("/api/schools/billing/cashbook/", self.payload(), format="json")
        original_id = original.data["entry"]["id"]
        invalid = self.client.post("/api/schools/billing/cashbook/", self.payload(direction="expense", amount="125.00", reference="", reversal_of=original_id), format="json")
        self.assertEqual(invalid.status_code, 409)
        valid = self.client.post("/api/schools/billing/cashbook/", self.payload(direction="expense", reference="", reversal_of=original_id, description="Reverse incorrect receipt"), format="json")
        self.assertEqual(valid.status_code, 201)

    def test_cashbook_entries_cannot_be_edited_or_deleted(self):
        entry = SchoolCashbookEntry.objects.create(school=self.school, direction="income", category="Fees", amount=Decimal("10.00"), currency="USD", transaction_date=date(2026, 12, 1), description="Test entry", recorded_by=self.admin)
        entry.description = "Changed"
        with self.assertRaises(ValueError):
            entry.save()
        with self.assertRaises(ValueError):
            entry.delete()

    def test_currency_summaries_never_combine_different_currencies(self):
        self.client.force_authenticate(self.admin)
        self.client.post("/api/schools/billing/cashbook/", self.payload(currency="USD"), format="json")
        self.client.post("/api/schools/billing/cashbook/", self.payload(currency="ZWG", reference="ZWG-001", amount="50.00"), format="json")
        response = self.client.get("/api/schools/billing/cashbook/")
        self.assertEqual({row["currency"] for row in response.data["currency_summaries"]}, {"USD", "ZWG"})

    def test_cashbook_csv_export_is_private_and_available_to_school_finance(self):
        self.client.force_authenticate(self.admin)
        self.client.post("/api/schools/billing/cashbook/", self.payload(), format="json")
        response = self.client.get("/api/schools/billing/cashbook/export/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/csv", response["Content-Type"])
        self.assertEqual(response["Cache-Control"], "private, no-store")
        self.assertIn(b"RCPT-001", response.content)
