from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ClientContactViewSet,
    ClientGroupViewSet,
    ClientOrganizationViewSet,
    StaffClientAssignmentViewSet,
)

app_name = "clients"

router = DefaultRouter()
router.register("groups", ClientGroupViewSet, basename="client-group")
router.register("", ClientOrganizationViewSet, basename="client-organization")

urlpatterns = [
    path(
        "<uuid:client_id>/contacts/",
        ClientContactViewSet.as_view({"get": "list", "post": "create"}),
        name="client-contacts",
    ),
    path(
        "<uuid:client_id>/assignments/",
        StaffClientAssignmentViewSet.as_view({"get": "list", "post": "create"}),
        name="client-assignments",
    ),
    path("", include(router.urls)),
]
