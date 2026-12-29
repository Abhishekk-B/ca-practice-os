from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import GSTReconRunStartView, GSTReconRunViewSet

app_name = "gst_recon"

router = DefaultRouter()
router.register("gst-recon/runs", GSTReconRunViewSet, basename="gst-recon-run")

urlpatterns = [
    path(
        "clients/<uuid:client_id>/gst-recon/runs/",
        GSTReconRunStartView.as_view(),
        name="client-gst-recon-start",
    ),
    path("", include(router.urls)),
]
