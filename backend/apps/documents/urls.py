from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ClientDocumentUploadUrlView,
    DocumentConfirmUploadView,
    DocumentDownloadView,
    DocumentViewSet,
)

app_name = "documents"

router = DefaultRouter()
router.register("documents", DocumentViewSet, basename="document")

urlpatterns = [
    path(
        "clients/<uuid:client_id>/documents/upload-url/",
        ClientDocumentUploadUrlView.as_view(),
        name="client-document-upload-url",
    ),
    path(
        "documents/<uuid:document_id>/confirm-upload/",
        DocumentConfirmUploadView.as_view(),
        name="document-confirm-upload",
    ),
    path(
        "documents/<uuid:document_id>/download/",
        DocumentDownloadView.as_view(),
        name="document-download",
    ),
    path("", include(router.urls)),
]
