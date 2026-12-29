"""Thin DRF ViewSet for user notifications."""
from django.db.models import QuerySet
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from . import selectors, services
from .models import Notification
from .serializers import NotificationSerializer


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """Recipient-scoped notification feed with explicit mark-read action."""

    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ["channel", "is_read", "status"]

    def get_queryset(self) -> QuerySet[Notification]:
        return selectors.get_notifications_for_user(user=self.request.user)

    @action(detail=True, methods=["post"], url_path="mark-read")
    def mark_read(self, request: Request, pk=None) -> Response:
        notification = services.mark_notification_read(actor=request.user, notification_id=pk)
        return Response(self.get_serializer(notification).data, status=status.HTTP_200_OK)
