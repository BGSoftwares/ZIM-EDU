"""Reliable asynchronous school operations.

The billing reminder command is idempotent and supports safe retries. Keep
financial state transitions in their existing transactional application flows;
tasks must not independently settle or mutate payments.
"""
from celery import shared_task
from django.core.management import call_command


@shared_task(
    bind=True,
    name="schools.send_subscription_notifications",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=900,
    retry_jitter=True,
    max_retries=5,
)
def send_subscription_notifications(self):
    """Run the idempotent daily subscription reminder command."""
    call_command("send_subscription_notifications")
    return {"status": "completed"}
