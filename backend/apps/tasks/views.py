"""Thin DRF ViewSets for maker-checker tasks, comments, and time logs."""
from uuid import UUID

from django.db.models import QuerySet
from django.http import Http404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.permissions import IsCAStaff
from apps.audit.services import get_client_ip

from . import selectors, services
from .models import Task, TaskComment, TimeLog
from .serializers import (
    TaskClientSerializer,
    TaskCommentCreateSerializer,
    TaskCommentSerializer,
    TaskCreateSerializer,
    TaskStaffSerializer,
    TaskTransitionSerializer,
    TimeLogCreateSerializer,
    TimeLogSerializer,
)


class TaskViewSet(viewsets.ModelViewSet):
    """Role-scoped Task ViewSet with explicit maker-checker transition endpoint."""

    permission_classes = [IsAuthenticated]
    filterset_fields = ["client_org", "status", "external_status", "priority", "assignee"]
    ordering_fields = ["due_date", "created_at", "priority"]
    http_method_names = ["get", "post", "head", "options"]

    def get_permissions(self):
        if self.request.method == "POST" and self.action == "create":
            return [IsCAStaff()]
        return super().get_permissions()

    def get_serializer_class(self):
        user = getattr(self.request, "user", None)
        if user and user.is_authenticated and user.is_client_user:
            return TaskClientSerializer
        return TaskStaffSerializer

    def get_queryset(self) -> QuerySet[Task]:
        return selectors.get_accessible_tasks(user=self.request.user)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = TaskCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = services.create_task(
            actor=request.user,
            data=serializer.validated_data,
            ip_address=get_client_ip(request),
        )
        return Response(TaskStaffSerializer(task).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], permission_classes=[IsCAStaff], url_path="transition")
    def transition(self, request: Request, pk: UUID | None = None) -> Response:
        serializer = TaskTransitionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = services.transition_task(
            actor=request.user,
            task_id=pk,
            target_status=serializer.validated_data["status"],
            comment_note=serializer.validated_data["comment"],
            ip_address=get_client_ip(request),
        )
        return Response(TaskStaffSerializer(task).data, status=status.HTTP_200_OK)


class TaskCommentViewSet(viewsets.ModelViewSet):
    """Comments on an accessible task; internal comments are hidden from clients."""

    serializer_class = TaskCommentSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self) -> QuerySet[TaskComment]:
        task_id = self.kwargs["task_id"]
        if selectors.get_task_for_actor(user=self.request.user, task_id=task_id) is None:
            raise Http404("Task not found.")
        return selectors.get_comments_for_task(user=self.request.user, task_id=task_id)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = TaskCommentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = services.add_task_comment(
            actor=request.user,
            task_id=self.kwargs["task_id"],
            body=serializer.validated_data["body"],
            is_internal=serializer.validated_data["is_internal"],
        )
        return Response(self.get_serializer(comment).data, status=status.HTTP_201_CREATED)


class TimeLogViewSet(viewsets.ModelViewSet):
    """CA staff time logs on an accessible task."""

    serializer_class = TimeLogSerializer
    permission_classes = [IsCAStaff]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self) -> QuerySet[TimeLog]:
        task_id = self.kwargs["task_id"]
        if selectors.get_task_for_actor(user=self.request.user, task_id=task_id) is None:
            raise Http404("Task not found.")
        return selectors.get_time_logs_for_task(user=self.request.user, task_id=task_id)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = TimeLogCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        entry = services.log_task_time(
            actor=request.user,
            task_id=self.kwargs["task_id"],
            logged_date=serializer.validated_data["logged_date"],
            minutes=serializer.validated_data["minutes"],
            notes=serializer.validated_data["notes"],
        )
        return Response(self.get_serializer(entry).data, status=status.HTTP_201_CREATED)
