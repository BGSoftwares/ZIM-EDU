from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from schools.models import School
from schools.academic_models import AcademicYear, Term, Curriculum, EducationLevel, Grade, ClassGroup, Enrollment, ParentStudentLink
from schools.accounting_models import SchoolCashbookEntry
from schools.fee_models import FeeSchedule, LearnerFeeInvoice, LearnerFeePayment


class SchoolFeeManagementTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Fees School", slug="fees-school", contact_email="fees@example.test", status=School.Status.APPROVED)
        self.other = School.objects.create(name="Other Fees School", slug="other-fees-school", contact_email="otherfees@example.test", status=School.Status.APPROVED)
        self.admin = User.objects.create_user(username="feesadmin", email="feesadmin@example.test", password="Strong-pass-12345", role=User.Role.SCHOOL_ADMIN, school=self.school)
        self.finance = User.objects.create_user(username="feesfinance", email="feesfinance@example.test", password="Strong-pass-12345", role=User.Role.FINANCE_OFFICER, school=self.school)
        self.student = User.objects.create_user(username="feesstudent", email="feesstudent@example.test", password="Strong-pass-12345", role=User.Role.STUDENT, school=self.school)
        self.parent = User.objects.create_user(username="feesparent", email="feesparent@example.test", password="Strong-pass-12345", role=User.Role.PARENT, school=self.school)
        self.foreign = User.objects.create_user(username="feesforeign", email="feesforeign@example.test", password="Strong-pass-12345", role=User.Role.PARENT, school=self.other)
        self.year = AcademicYear.objects.create(school=self.school, name="2027", start_date=date(2027, 1, 1), end_date=date(2027, 12, 31), is_current=True)
        self.term = Term.objects.create(school=self.school, academic_year=self.year, name="Term 1", sequence=1, start_date=date(2027, 1, 1), end_date=date(2027, 4, 30))
        curriculum = Curriculum.objects.create(school=self.school, name="ZIMSEC", code="zimsec")
        level = EducationLevel.objects.create(school=self.school, curriculum=curriculum, name="O Level")
        grade = Grade.objects.create(school=self.school, level=level, name="Form 4")
        self.group = ClassGroup.objects.create(school=self.school, academic_year=self.year, grade=grade, name="Form 4A")
        Enrollment.objects.create(school=self.school, student=self.student, class_group=self.group, enrolled_on=date(2027, 1, 10))
        ParentStudentLink.objects.create(school=self.school, parent=self.parent, student=self.student)
        self.schedule = FeeSchedule.objects.create(school=self.school, academic_year=self.year, term=self.term, class_group=self.group, name="Term 1 Fees", currency="USD", created_by=self.admin)
        from schools.fee_models import FeeScheduleItem
        FeeScheduleItem.objects.create(schedule=self.schedule, description="Tuition", amount=Decimal("100.00"))

    def test_school_admin_creates_schedule_and_generates_idempotent_invoices(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post("/api/schools/billing/fees/invoices/", {"schedule": self.schedule.id, "due_at": "2027-03-01"}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["created"], 1)
        second = self.client.post("/api/schools/billing/fees/invoices/", {"schedule": self.schedule.id}, format="json")
        self.assertEqual(second.data["created"], 0)
        self.assertEqual(LearnerFeeInvoice.objects.filter(school=self.school).count(), 1)

    def create_invoice(self):
        self.client.force_authenticate(self.admin)
        self.client.post("/api/schools/billing/fees/invoices/", {"schedule": self.schedule.id}, format="json")
        return LearnerFeeInvoice.objects.get(student=self.student, term=self.term)

    def test_parent_can_only_view_linked_learner_invoices(self):
        invoice = self.create_invoice()
        self.client.force_authenticate(self.parent)
        response = self.client.get("/api/schools/billing/fees/invoices/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.data["invoices"]], [invoice.id])
        self.client.force_authenticate(self.foreign)
        self.assertEqual(self.client.get("/api/schools/billing/fees/invoices/").data["invoices"], [])

    def test_parent_payment_submission_and_finance_verification_updates_cashbook(self):
        invoice = self.create_invoice()
        self.client.force_authenticate(self.parent)
        submitted = self.client.post(f"/api/schools/billing/fees/invoices/{invoice.id}/payments/", {
            "provider": "ecocash", "provider_reference": "ECOPHASE22-001", "amount": "60.00"
        }, format="json")
        self.assertEqual(submitted.status_code, 201, submitted.data)
        payment = LearnerFeePayment.objects.get(pk=submitted.data["id"])
        self.assertEqual(payment.status, LearnerFeePayment.Status.PENDING)
        self.client.force_authenticate(self.finance)
        verified = self.client.post(f"/api/schools/billing/fees/payments/{payment.id}/review/", {"decision": "verify"}, format="json")
        self.assertEqual(verified.status_code, 200, verified.data)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, LearnerFeeInvoice.Status.PARTIAL)
        self.assertEqual(SchoolCashbookEntry.objects.filter(school=self.school, reference=f"FEE-PAY-{payment.id}").count(), 1)

    def test_payment_cannot_exceed_balance_or_reuse_reference(self):
        invoice = self.create_invoice()
        self.client.force_authenticate(self.student)
        too_much = self.client.post(f"/api/schools/billing/fees/invoices/{invoice.id}/payments/", {
            "provider_reference": "TOO-MUCH", "amount": "101.00"
        }, format="json")
        self.assertEqual(too_much.status_code, 409)
        first = self.client.post(f"/api/schools/billing/fees/invoices/{invoice.id}/payments/", {
            "provider_reference": "UNIQUE-22", "amount": "50.00"
        }, format="json")
        self.assertEqual(first.status_code, 201)
        duplicate = self.client.post(f"/api/schools/billing/fees/invoices/{invoice.id}/payments/", {
            "provider_reference": "UNIQUE-22", "amount": "50.00"
        }, format="json")
        self.assertEqual(duplicate.status_code, 409)

    def test_student_cannot_view_or_submit_for_another_learner(self):
        invoice = self.create_invoice()
        stranger = User.objects.create_user(username="feesstranger", email="stranger@example.test", password="Strong-pass-12345", role=User.Role.STUDENT, school=self.school)
        self.client.force_authenticate(stranger)
        self.assertEqual(self.client.get("/api/schools/billing/fees/invoices/").data["invoices"], [])
        denied = self.client.post(f"/api/schools/billing/fees/invoices/{invoice.id}/payments/", {"provider_reference":"STRANGER","amount":"10"}, format="json")
        self.assertEqual(denied.status_code, 403)

    def test_only_school_finance_can_review_payments(self):
        invoice = self.create_invoice()
        self.client.force_authenticate(self.parent)
        response = self.client.post(f"/api/schools/billing/fees/invoices/{invoice.id}/payments/", {"provider_reference":"REVIEW-TEST","amount":"20"}, format="json")
        payment_id = response.data["id"]
        self.assertEqual(self.client.get("/api/schools/billing/fees/payments/pending/").status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.post(f"/api/schools/billing/fees/payments/{payment_id}/review/", {"decision":"reject"}, format="json").status_code, 200)


    def test_foreign_school_finance_cannot_read_or_review_fee_payments(self):
        invoice = self.create_invoice()
        self.client.force_authenticate(self.parent)
        submitted = self.client.post(
            f"/api/schools/billing/fees/invoices/{invoice.id}/payments/",
            {"provider_reference": "CROSS-TENANT-REVIEW", "amount": "25.00"},
            format="json",
        )
        self.assertEqual(submitted.status_code, 201, submitted.data)
        payment_id = submitted.data["id"]
        foreign_finance = User.objects.create_user(
            username="foreignfeesfinance",
            email="foreignfeesfinance@example.test",
            password="Strong-pass-12345",
            role=User.Role.FINANCE_OFFICER,
            school=self.other,
        )

        self.client.force_authenticate(foreign_finance)
        self.assertEqual(self.client.get("/api/schools/billing/fees/invoices/").data["invoices"], [])
        self.assertEqual(self.client.get("/api/schools/billing/fees/payments/pending/").data, [])
        denied = self.client.post(
            f"/api/schools/billing/fees/payments/{payment_id}/review/",
            {"decision": "verify"},
            format="json",
        )
        self.assertEqual(denied.status_code, 404)
        self.assertEqual(
            self.client.get(f"/api/schools/billing/fees/invoices/{invoice.id}/receipt/").status_code,
            404,
        )

        payment = LearnerFeePayment.objects.get(pk=payment_id)
        invoice.refresh_from_db()
        self.assertEqual(payment.status, LearnerFeePayment.Status.PENDING)
        self.assertEqual(invoice.status, LearnerFeeInvoice.Status.ISSUED)
        self.assertFalse(
            SchoolCashbookEntry.objects.filter(
                school=self.school, reference=f"FEE-PAY-{payment_id}"
            ).exists()
        )

    def test_foreign_school_admin_cannot_create_fee_schedule_with_foreign_academic_ids(self):
        foreign_admin = User.objects.create_user(
            username="foreignfeesadmin",
            email="foreignfeesadmin@example.test",
            password="Strong-pass-12345",
            role=User.Role.SCHOOL_ADMIN,
            school=self.other,
        )
        self.client.force_authenticate(foreign_admin)
        response = self.client.post(
            "/api/schools/billing/fees/schedules/",
            {
                "academic_year": self.year.id,
                "term": self.term.id,
                "class_group": self.group.id,
                "name": "Cross-school schedule attempt",
                "currency": "USD",
                "items": [{"description": "Tuition", "amount": "100.00"}],
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(
            FeeSchedule.objects.filter(name="Cross-school schedule attempt").exists()
        )
