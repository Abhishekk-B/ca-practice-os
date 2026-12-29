from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import TaskCommentViewSet, TaskViewSet, TimeLogViewSet

app_name = "tasks"

router = DefaultRouter()
router.register("", TaskViewSet, basename="task")

urlpatterns = [
    path(
        "<uuid:task_id>/comments/",
        TaskCommentViewSet.as_view({"get": "list", "post": "create"}),
        name="task-comments",
    ),
    path(
        "<uuid:task_id>/time-logs/",
        TimeLogViewSet.as_view({"get": "list", "post": "create"}),
        name="task-time-logs",
    ),
    path("", include(router.urls)),
]
