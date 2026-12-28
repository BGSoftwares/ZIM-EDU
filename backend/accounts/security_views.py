from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .audit import record_audit_event
from .models import AuditEvent
from .permissions import IsPlatformAdministrator

User = get_user_model()


class PlatformSecurityAuditView(APIView):
    permission_classes = [IsPlatformAdministrator]

    def get(self, request):
        since = timezone.now() - timedelta(days=30)
        events = AuditEvent.objects.filter(
            created_at__gte=since,
            action__startswith="auth.",
        ).select_related("actor").order_by("-created_at")[:100]
        rows = [{
            "id": event.pk,
            "action": event.action,
            "actor": event.actor.username if event.actor else "System / unknown",
            "target_type": event.target_type,
            "target_id": event.target_id,
            "ip_address": event.ip_address,
            "created_at": event.created_at.isoformat(),
            "metadata": {
                key: value for key, value in (event.metadata or {}).items()
                if key in {"failure", "reason", "source"}
            },
        } for event in events]

        failed = AuditEvent.objects.filter(
            action="auth.login_failed",
            created_at__gte=timezone.now() - timedelta(minutes=15),
            ip_address__isnull=False,
        ).values("ip_address").annotate(attempts=Count("id")).filter(attempts__gte=5).order_by("-attempts")[:20]
        return Response({
            "events": rows,
            "suspicious_sources": [{
                "ip_address": item["ip_address"],
                "failed_attempts_15m": item["attempts"],
            } for item in failed],
            "window_days": 30,
        })


class PlatformAdminMfaResetView(APIView):
    permission_classes = [IsPlatformAdministrator]

    def post(self, request):
        actor = request.user
        if not actor.is_superuser:
            return Response({"detail": "Only the primary platform superuser can reset another platform administrator's MFA."}, status=status.HTTP_403_FORBIDDEN)
        username = str(request.data.get("username", "")).strip()
        reason = str(request.data.get("reason", "")).strip()
        if not username or len(reason) < 12 or len(reason) > 500:
            return Response({"detail": "Provide the administrator username and a reason of at least 12 characters."}, status=status.HTTP_400_BAD_REQUEST)
        target = User.objects.filter(username__iexact=username).first()
        if not target or not target.is_platform_admin:
            return Response({"detail": "The platform administrator account was not found."}, status=status.HTTP_404_NOT_FOUND)
        if target.pk == actor.pk:
            return Response({"detail": "Use your own authenticated MFA settings to manage your authenticator."}, status=status.HTTP_400_BAD_REQUEST)
        if not target.mfa_enabled:
            return Response({"detail": "MFA is not enabled for this account."}, status=status.HTTP_400_BAD_REQUEST)

        target.mfa_enabled = False
        target.mfa_secret_encrypted = ""
        target.mfa_pending_secret_encrypted = ""
        target.mfa_pending_secret_created_at = None
        target.mfa_recovery_codes = []
        target.save(update_fields=[
            "mfa_enabled", "mfa_secret_encrypted", "mfa_pending_secret_encrypted",
            "mfa_pending_secret_created_at", "mfa_recovery_codes",
        ])
        record_audit_event(
            action="auth.mfa_admin_reset",
            actor=actor,
            school=target.school,
            target=target,
            metadata={"reason": reason, "source": "platform_security_console"},
            request=request,
        )
        return Response({"detail": "MFA credentials were reset. The administrator must enrol a new authenticator before accessing protected platform functions when mandatory MFA policy is enabled."})
