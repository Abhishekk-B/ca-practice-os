"""DRF serializers for tasks, comments, time logs, and state transitions."""
from rest_framework import serializers

from .models import Task, TaskComment, TaskPriority, TaskStatus, TimeLog


class TaskStaffSerializer(serializers.ModelSerializer):
    client_org_name = serializers.CharField(source="client_org.name", read_only=True)
    assignee_email = serializers.EmailField(source="assignee.email", read_only=True, allow_null=True)
    reviewer_email = serializers.EmailField(source="reviewer.email", read_only=True, allow_null=True)
    approver_email = serializers.EmailField(source="approver.email", read_only=True, allow_null=True)

    class Meta:
        model = Task
        fields = [
            "id",
            "client_org",
            "client_org_name",
            "compliance_event",
            "title",
            "description",
            "assignee",
            "assignee_email",
            "reviewer",
            "reviewer_email",
            "approver",
            "approver_email",
            "status",
            "external_status",
            "priority",
            "due_date",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class TaskClientSerializer(serializers.ModelSerializer):
    """External-safe task view exposing mapped external_status to client portal users."""

    client_org_name = serializers.CharField(source="client_org.name", read_only=True)

    class Meta:
        model = Task
        fields = [
            "id",
            "client_org",
            "client_org_name",
            "title",
            "external_status",
            "due_date",
            "created_at",
        ]
        read_only_fields = fields


class TaskCreateSerializer(serializers.Serializer):
    client_org_id = serializers.UUIDField()
    compliance_event_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    title = serializers.CharField(max_length=255)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    assignee_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    reviewer_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    priority = serializers.ChoiceField(choices=TaskPriority.choices, default=TaskPriority.MEDIUM)
    due_date = serializers.DateField(required=False, allow_null=True, default=None)


class TaskTransitionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=TaskStatus.choices)
    comment = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)


class TaskCommentSerializer(serializers.ModelSerializer):
    author_email = serializers.EmailField(source="author.email", read_only=True)

    class Meta:
        model = TaskComment
        fields = ["id", "task", "author", "author_email", "body", "is_internal", "created_at"]
        read_only_fields = ["id", "task", "author", "author_email", "created_at"]


class TaskCommentCreateSerializer(serializers.Serializer):
    body = serializers.CharField(max_length=4000)
    is_internal = serializers.BooleanField(default=True)


class TimeLogSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)

    class Meta:
        model = TimeLog
        fields = ["id", "task", "user", "user_email", "logged_date", "minutes", "notes", "created_at"]
        read_only_fields = ["id", "task", "user", "user_email", "created_at"]


class TimeLogCreateSerializer(serializers.Serializer):
    logged_date = serializers.DateField()
    minutes = serializers.IntegerField(min_value=1, max_value=1440)
    notes = serializers.CharField(required=False, allow_blank=True, default="", max_length=500)
