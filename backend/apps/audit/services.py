"""Audit logging service utilities."""
import json
from typing import Any

from django.core.serializers.json import DjangoJSONEncoder

from apps.audit.models import AuditLog


def _extract_client_ip(request) -> str | None:
    if request is None:
        return None
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def _sanitize_changes(changes: dict[str, Any] | None) -> dict[str, Any]:
    if not changes:
        return {}
    return json.loads(json.dumps(changes, cls=DjangoJSONEncoder))


def record_audit_log(
    *,
    action: str,
    resource_type: str,
    resource_id: str = "",
    organization=None,
    actor=None,
    changes: dict[str, Any] | None = None,
    request=None,
) -> AuditLog:
    """Create an immutable audit log entry."""
    safe_actor = actor if getattr(actor, "is_authenticated", False) else None
    return AuditLog.objects.create(
        organization=organization,
        actor=safe_actor,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id),
        changes=_sanitize_changes(changes),
        ip_address=_extract_client_ip(request),
    )
