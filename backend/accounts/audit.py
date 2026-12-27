from .models import AuditEvent

def record_audit_event(*, action, actor=None, school=None, target=None, metadata=None, request=None):
    # REMOTE_ADDR is used directly; forwarded headers are only trustworthy when a
    # reverse proxy has been explicitly configured to overwrite them.
    ip_address = request.META.get("REMOTE_ADDR") if request is not None else None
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
