"""Admin registrations for tasks, comments, and time logs."""
from django.contrib import admin

from .models import Task, TaskComment, TimeLog


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ("title", "client_org", "status", "external_status", "priority", "due_date")
    list_filter = ("status", "external_status", "priority")
    search_fields = ("title", "client_org__name")


@admin.register(TaskComment)
class TaskCommentAdmin(admin.ModelAdmin):
    list_display = ("task", "author", "is_internal", "created_at")
    list_filter = ("is_internal",)


@admin.register(TimeLog)
class TimeLogAdmin(admin.ModelAdmin):
    list_display = ("task", "user", "logged_date", "minutes")
