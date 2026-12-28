import logging

from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.urls import reverse

logger = logging.getLogger(__name__)
EMAIL_VERIFICATION_SALT = "zimedu.accounts.email-verification"
EMAIL_VERIFICATION_MAX_AGE = 24 * 60 * 60


def send_verification_email(user):
    """Send a short-lived, signed verification link without storing a raw token."""
    token = signing.dumps({"user_id": user.pk, "email": user.email}, salt=EMAIL_VERIFICATION_SALT, compress=True)
    verify_url = f"{settings.FRONTEND_BASE_URL}/#email_verify=1&token={token}"
    message = (
        f"Hello {user.first_name or user.username},\n\n"
        "Please verify the email address for your ZIM EDU account using this link. "
        "The link expires after 24 hours.\n\n"
        f"{verify_url}\n\n"
        "If you did not create this account, you can ignore this email."
    )
    try:
        send_mail(
            "Verify your ZIM EDU email address",
            message,
            settings.DEFAULT_FROM_EMAIL,
            [user.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception("ZIM EDU email verification delivery failed.")
