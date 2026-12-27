from .models import AuditEvent

def record_audit_event(*, action, actor=None, school=None, target=None, metadata=None, request=None):
    ip_address = None
    if request is not None:
        forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
        ip_address = forwarded.split(",")[0].strip() if forwarded else request.META.get("REMOTE_ADDR")
    target_type = target.__class__.__name__ if target is not None else ""
    target_id = str(target.pk) if target is not None and getattr(target, "pk", None) else ""
    return AuditEvent.objects.create(
        action=action,
        actor=actor,
        school=school,
        target_type=target_type,
        target_id=target_id,
        metadata=metadata or {},
        ip_address=ip_address or None,
    )
