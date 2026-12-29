from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AIUsageLogViewSet

app_name = "ai_gateway"

router = DefaultRouter()
router.register("usage-logs", AIUsageLogViewSet, basename="ai-usage-log")

urlpatterns = [
    path("", include(router.urls)),
]
