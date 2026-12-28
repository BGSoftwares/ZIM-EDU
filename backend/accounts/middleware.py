import time

from django.contrib.auth import logout
from django.contrib.auth.models import AnonymousUser


class SessionLifecycleMiddleware:
    """Enforce idle and absolute lifetimes for authenticated browser sessions."""

    STARTED_AT_KEY = "_zimedu_session_started_at"
    LAST_ACTIVITY_KEY = "_zimedu_last_activity_at"

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            now = int(time.time())
            started_at = request.session.get(self.STARTED_AT_KEY)
            last_activity_at = request.session.get(self.LAST_ACTIVITY_KEY)

            if started_at is None:
                started_at = now
                request.session[self.STARTED_AT_KEY] = started_at
            if last_activity_at is None:
                last_activity_at = now

            idle_timeout = int(getattr(
                __import__("django.conf", fromlist=["settings"]).settings,
                "ZIMEDU_SESSION_IDLE_TIMEOUT", 30 * 60,
            ))
            absolute_timeout = int(getattr(
                __import__("django.conf", fromlist=["settings"]).settings,
                "ZIMEDU_SESSION_ABSOLUTE_TIMEOUT", 12 * 60 * 60,
            ))

            expired = (
                now - int(last_activity_at) > idle_timeout
                or now - int(started_at) > absolute_timeout
            )
            if expired:
                logout(request)
                request.user = AnonymousUser()
            else:
                request.session[self.LAST_ACTIVITY_KEY] = now

        return self.get_response(request)
