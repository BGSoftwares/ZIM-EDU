import logging

from django.conf import settings
from django.utils import timezone
from accounts.permissions import IsApprovedSchoolMember
from rest_framework.response import Response
from rest_framework.views import APIView

from .commercial_models import BillingNotification

logger = logging.getLogger(__name__)


def _school_admin_notifications(user):
    return getattr(user, "role", None) == "school_admin" and bool(user.school_id)


class BillingNotificationListView(APIView):
    permission_classes = [IsApprovedSchoolMember]

    def get(self, request):
        if not _school_admin_notifications(request.user):
            return Response({"detail": "Billing notifications are available to school administrators."}, status=403)
        queryset = BillingNotification.objects.filter(
            user=request.user, school_id=request.user.school_id
        ).select_related("subscription", "subscription__plan")
        unread_count = queryset.filter(read_at__isnull=True).count()
        notifications = queryset[:50]
        return Response({
            "unread_count": unread_count,
            "notifications": [{
                "id": item.id,
                "event_type": item.event_type,
                "title": item.title,
                "message": item.message,
                "created_at": item.created_at,
                "read_at": item.read_at,
                "email_status": item.email_status,
                "plan_name": item.subscription.plan.name,
                "ends_at": item.subscription.ends_at,
            } for item in notifications],
        })


class BillingNotificationReadView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, notification_id):
        if not _school_admin_notifications(request.user):
            return Response({"detail": "Billing notifications are available to school administrators."}, status=403)
        updated = BillingNotification.objects.filter(
            pk=notification_id, user=request.user, school_id=request.user.school_id,
            read_at__isnull=True,
        ).update(read_at=timezone.now())
        if not updated and not BillingNotification.objects.filter(
            pk=notification_id, user=request.user, school_id=request.user.school_id,
        ).exists():
            return Response({"detail": "Notification not found."}, status=404)
        return Response({"marked_read": True})
