"""Read-only API views for audit logs."""
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.audit.models import AuditLog
from apps.audit.serializers import AuditLogSerializer
from common.permissions import IsAuditViewer
from common.responses import success_response


@extend_schema_view(
    list=extend_schema(summary="List organization audit logs", tags=["Audit Logs"]),
    retrieve=extend_schema(summary="Retrieve audit log entry", tags=["Audit Logs"]),
)
class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """Organization-isolated read-only audit trail."""

    serializer_class = AuditLogSerializer
    permission_classes = [IsAuthenticated, IsAuditViewer]
    filterset_fields = ["action", "resource_type"]
    search_fields = ["action", "resource_type", "resource_id", "actor__email"]
    ordering_fields = ["created_at", "action"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return AuditLog.objects.none()
        qs = AuditLog.objects.select_related("actor", "organization")
        if user.is_super_admin:
            return qs
        if user.organization_id:
            return qs.filter(organization_id=user.organization_id)
        return AuditLog.objects.none()

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        return success_response(data=AuditLogSerializer(instance).data)
