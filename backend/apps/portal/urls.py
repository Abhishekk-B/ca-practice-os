from django.urls import path

from .views import PortalDashboardView

app_name = "portal"

urlpatterns = [
    path("dashboard/", PortalDashboardView.as_view(), name="portal-dashboard"),
]
