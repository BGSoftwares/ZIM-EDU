import logging

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from schools.commercial_models import BillingNotification, SchoolSubscription
from schools.models import School

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Create idempotent school subscription reminders and optionally email school administrators."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Report reminders without creating or sending them.")

    def handle(self, *args, **options):
        today = timezone.localdate()
        subscriptions = SchoolSubscription.objects.filter(
            status__in=[
                SchoolSubscription.Status.ACTIVE,
                SchoolSubscription.Status.TRIALING,
                SchoolSubscription.Status.PAST_DUE,
            ],
            ends_at__isnull=False,
            school__status=School.Status.APPROVED,
        ).select_related("school", "plan")
        created_count = 0
        email_count = 0
        dry_run = options["dry_run"]

        for subscription in subscriptions.iterator():
            remaining = (timezone.localdate(subscription.ends_at) - today).days
            if remaining < 0:
                event_type = BillingNotification.EventType.SUBSCRIPTION_EXPIRED
                title = "Your ZIM EDU subscription has expired"
                stage = "expired"
                detail = "Your current subscription period has ended. Contact ZIM EDU platform support to arrange renewal."
            elif remaining <= 1:
                event_type = BillingNotification.EventType.RENEWAL_1_DAY
                title = "Your ZIM EDU subscription ends soon"
                stage = "1-day"
                detail = "Your subscription is due to end within one day. Please arrange renewal to avoid interruption."
            elif remaining <= 7:
                event_type = BillingNotification.EventType.RENEWAL_7_DAY
                title = "Your ZIM EDU subscription renewal is due"
                stage = "7-day"
                detail = f"Your subscription ends in {remaining} days. Please arrange renewal before the end date."
            elif remaining <= 30:
                event_type = BillingNotification.EventType.RENEWAL_30_DAY
                title = "Your ZIM EDU subscription renewal is approaching"
                stage = "30-day"
                detail = f"Your subscription ends in {remaining} days. Review your plan and arrange renewal in advance."
            else:
                continue

            recipients = User.objects.filter(
                school_id=subscription.school_id,
                role=User.Role.SCHOOL_ADMIN,
                is_active=True,
            ).exclude(email="")
            message = (
                f"{detail}\n\n"
                f"School: {subscription.school.name}\n"
                f"Plan: {subscription.plan.name}\n"
                f"Subscription end date: {timezone.localtime(subscription.ends_at).strftime('%d %B %Y')}\n\n"
                "This reminder does not automatically renew your subscription or collect a payment. "
                "Please contact the ZIM EDU platform administrator for renewal arrangements."
            )

            for recipient in recipients.iterator():
                key = f"subscription:{subscription.pk}:{stage}:user:{recipient.pk}"
                if dry_run:
                    self.stdout.write(f"Would notify {recipient.email} — {subscription.school.name} — {stage}")
                    continue

                notification, created = BillingNotification.objects.get_or_create(
                    idempotency_key=key,
                    defaults={
                        "user": recipient,
                        "school": subscription.school,
                        "subscription": subscription,
                        "event_type": event_type,
                        "title": title,
                        "message": message,
                    },
                )
                if created:
                    created_count += 1
                elif notification.email_status == BillingNotification.EmailStatus.SENT:
                    continue

                if not getattr(settings, "ZIMEDU_BILLING_EMAIL_NOTIFICATIONS_ENABLED", False):
                    continue
                if not recipient.email_verified:
                    continue
                try:
                    send_mail(
                        title,
                        f"Hello {recipient.first_name or recipient.username},\n\n{message}",
                        settings.DEFAULT_FROM_EMAIL,
                        [recipient.email],
                        fail_silently=False,
                    )
                    notification.email_status = BillingNotification.EmailStatus.SENT
                    notification.email_sent_at = timezone.now()
                    notification.email_error = ""
                    notification.save(update_fields=["email_status", "email_sent_at", "email_error"])
                    email_count += 1
                except Exception:
                    logger.exception("Subscription reminder email delivery failed for notification %s", notification.pk)
                    notification.email_status = BillingNotification.EmailStatus.FAILED
                    notification.email_error = "Email delivery failed; check server mail configuration and logs."
                    notification.save(update_fields=["email_status", "email_error"])

        if dry_run:
            self.stdout.write(self.style.WARNING("Dry run complete; no notifications were created and no emails were sent."))
        else:
            self.stdout.write(self.style.SUCCESS(
                f"Created {created_count} in-app subscription notification(s); sent {email_count} email reminder(s)."
            ))
