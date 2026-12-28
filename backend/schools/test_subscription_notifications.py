from datetime import timedelta
from decimal import Decimal

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import User
from schools.models import School
from schools.commercial_models import BillingNotification, SchoolSubscription, SubscriptionPlan


class SubscriptionNotificationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(
            name="Reminder Test School", slug="reminder-test-school",
            contact_email="office@reminder.test", status=School.Status.APPROVED,
        )
        self.other_school = School.objects.create(
            name="Other Reminder School", slug="other-reminder-school",
            contact_email="office@other-reminder.test", status=School.Status.APPROVED,
        )
        self.admin = User.objects.create_user(
            username="reminderadmin", email="admin@reminder.test",
            password="Strong-reminder-pass-123", role=User.Role.SCHOOL_ADMIN,
            school=self.school, email_verified=True,
        )
        self.other_admin = User.objects.create_user(
            username="otherreminderadmin", email="admin@other-reminder.test",
            password="Strong-reminder-pass-123", role=User.Role.SCHOOL_ADMIN,
            school=self.other_school, email_verified=True,
        )
        self.plan = SubscriptionPlan.objects.create(
            code="reminder-plan", name="Reminder Plan", currency="USD",
            price=Decimal("20.00"), billing_interval="monthly",
        )
        self.subscription = SchoolSubscription.objects.create(
            school=self.school, plan=self.plan, status=SchoolSubscription.Status.ACTIVE,
            starts_at=timezone.now(), ends_at=timezone.now() + timedelta(days=6),
        )

    @override_settings(
        ZIMEDU_BILLING_EMAIL_NOTIFICATIONS_ENABLED=True,
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    )
    def test_command_creates_in_app_and_email_reminder_once(self):
        call_command("send_subscription_notifications")
        call_command("send_subscription_notifications")

        self.assertEqual(BillingNotification.objects.filter(user=self.admin).count(), 1)
        notification = BillingNotification.objects.get(user=self.admin)
        self.assertEqual(notification.event_type, BillingNotification.EventType.RENEWAL_7_DAY)
        self.assertEqual(notification.email_status, BillingNotification.EmailStatus.SENT)
        self.assertIsNotNone(notification.email_sent_at)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.admin.email])

    def test_dry_run_does_not_create_notifications_or_send_email(self):
        call_command("send_subscription_notifications", "--dry-run")
        self.assertFalse(BillingNotification.objects.exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_notification_list_and_read_are_restricted_to_own_school_user(self):
        notification = BillingNotification.objects.create(
            user=self.admin, school=self.school, subscription=self.subscription,
            event_type=BillingNotification.EventType.RENEWAL_7_DAY,
            title="Renewal reminder", message="Please renew.",
            idempotency_key="test-notification-own-user",
        )
        other_notification = BillingNotification.objects.create(
            user=self.other_admin, school=self.other_school,
            subscription=SchoolSubscription.objects.create(
                school=self.other_school, plan=self.plan,
                status=SchoolSubscription.Status.ACTIVE,
                starts_at=timezone.now(), ends_at=timezone.now() + timedelta(days=5),
            ),
            event_type=BillingNotification.EventType.RENEWAL_7_DAY,
            title="Other reminder", message="Private.",
            idempotency_key="test-notification-other-user",
        )

        self.client.force_authenticate(self.admin)
        response = self.client.get("/api/schools/billing/notifications/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["unread_count"], 1)
        self.assertEqual([row["id"] for row in response.data["notifications"]], [notification.id])

        forbidden = self.client.post(f"/api/schools/billing/notifications/{other_notification.id}/read/")
        self.assertEqual(forbidden.status_code, 404)
        self.assertIsNone(other_notification.read_at)

        marked = self.client.post(f"/api/schools/billing/notifications/{notification.id}/read/")
        self.assertEqual(marked.status_code, 200)
        notification.refresh_from_db()
        self.assertIsNotNone(notification.read_at)

    def test_non_school_admin_cannot_access_billing_notifications(self):
        learner = User.objects.create_user(
            username="reminderlearner", email="learner@reminder.test",
            password="Strong-learner-pass-123", role=User.Role.STUDENT, school=self.school,
        )
        self.client.force_authenticate(learner)
        self.assertEqual(self.client.get("/api/schools/billing/notifications/").status_code, 403)

    def test_expired_subscription_generates_expiry_notice(self):
        self.subscription.starts_at = timezone.now() - timedelta(days=40)
        self.subscription.ends_at = timezone.now() - timedelta(days=1)
        self.subscription.save(update_fields=["starts_at", "ends_at"])
        call_command("send_subscription_notifications")
        notification = BillingNotification.objects.get(user=self.admin)
        self.assertEqual(notification.event_type, BillingNotification.EventType.SUBSCRIPTION_EXPIRED)
