"""API views for user notifications."""
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.notifications.models import Notification
from apps.notifications.serializers import NotificationSerializer
from apps.notifications.services import mark_all_notifications_read, mark_notification_read
from common.responses import success_response


@extend_schema_view(
    list=extend_schema(summary="List current user's notifications", tags=["Notifications"]),
    retrieve=extend_schema(summary="Retrieve notification", tags=["Notifications"]),
)
class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """User- and organization-isolated notification inbox."""

    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["is_read", "notification_type"]
    ordering_fields = ["created_at", "is_read"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return Notification.objects.none()
        qs = Notification.objects.filter(recipient=user)
        if user.organization_id:
            qs = qs.filter(organization_id=user.organization_id)
        return qs

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        return success_response(data=NotificationSerializer(self.get_object()).data)

    @extend_schema(request=None, responses={200: NotificationSerializer}, summary="Mark notification as read", tags=["Notifications"])
    @action(detail=True, methods=["patch"], url_path="read")
    def mark_read(self, request: Request, pk=None) -> Response:
        notif = mark_notification_read(notification=self.get_object())
        return success_response(data=NotificationSerializer(notif).data)

    @extend_schema(request=None, responses={200: dict}, summary="Mark all notifications as read", tags=["Notifications"])
    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request: Request) -> Response:
        updated = mark_all_notifications_read(user=request.user)
        return success_response(data={"marked_read": updated})

    @extend_schema(responses={200: dict}, summary="Get unread notification count", tags=["Notifications"])
    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request: Request) -> Response:
        count = self.get_queryset().filter(is_read=False).count()
        return success_response(data={"unread_count": count})
