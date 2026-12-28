"""Subscription entitlement checks shared by school-facing API endpoints."""
from django.conf import settings
from django.utils import timezone
from .commercial_models import SchoolSubscription


def current_subscription(school_id):
    if not school_id:
        return None
    now = timezone.now()
    return (
        SchoolSubscription.objects.select_related("plan")
        .filter(school_id=school_id, status__in=("active", "trialing"), starts_at__lte=now)
        .filter(ends_at__isnull=True)
        .first()
        or SchoolSubscription.objects.select_related("plan")
        .filter(school_id=school_id, status__in=("active", "trialing"), starts_at__lte=now, ends_at__gt=now)
        .first()
    )


def entitlement_error(school_id, feature):
    if not getattr(settings, "BILLING_ENFORCEMENT_ENABLED", False):
        return None
    from rest_framework import status
    from rest_framework.response import Response

    subscription = current_subscription(school_id)
    if subscription is None:
        return Response(
            {"code": "subscription_required", "detail": "An active school subscription is required for this feature."},
            status=status.HTTP_402_PAYMENT_REQUIRED,
        )
    features = subscription.plan.features
    if isinstance(features, list) and features and feature not in features:
        return Response(
            {"code": "feature_not_in_plan", "detail": "This feature is not included in your school's subscription plan."},
            status=status.HTTP_403_FORBIDDEN,
        )
    if isinstance(features, dict) and features.get(feature) is False:
        return Response(
            {"code": "feature_not_in_plan", "detail": "This feature is not included in your school's subscription plan."},
            status=status.HTTP_403_FORBIDDEN,
        )
    return None

def learner_limit_error(school_id, current_count):
    """Return a response when the assigned plan's learner cap has been reached."""
    if not getattr(settings, "BILLING_ENFORCEMENT_ENABLED", False):
        return None
    from rest_framework.response import Response
    blocked = entitlement_error(school_id, "students")
    if blocked:
        return blocked
    subscription = current_subscription(school_id)
    if subscription is None:
        return None
    limit = subscription.plan.max_students
    if limit is not None and current_count >= limit:
        return Response(
            {"code": "learner_limit_reached", "detail": "Your subscription's learner limit has been reached. Upgrade the plan to add more learners."},
            status=403,
        )
    return None
