from django.db import connection
from django.http import JsonResponse
from django.views.decorators.http import require_GET


@require_GET
def live(request):
    """Liveness probe: confirm the Django process can serve a request."""
    return JsonResponse({"status": "ok", "service": "zim-edu-api"})


@require_GET
def health(request):
    """Backward-compatible readiness probe; require the database to be reachable."""
    try:
        connection.ensure_connection()
    except Exception:
        # Keep infrastructure details out of the public response.
        return JsonResponse(
            {"status": "unavailable", "service": "zim-edu-api"},
            status=503,
        )

    return JsonResponse({
        "status": "ok",
        "service": "zim-edu-api",
        "dependencies": {"database": "ok"},
    })
