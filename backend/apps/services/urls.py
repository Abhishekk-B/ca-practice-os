from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
    ClientServiceSubscriptionViewSet,
    OnboardingChecklistItemViewSet,
    ServiceCatalogViewSet,
)

app_name = "services"

router = DefaultRouter()
router.register("services/catalog", ServiceCatalogViewSet, basename="service-catalog")
router.register("services/subscriptions", ClientServiceSubscriptionViewSet, basename="subscription")
router.register("services/checklists", OnboardingChecklistItemViewSet, basename="checklist-item")

urlpatterns = [
    path(
        "clients/<uuid:client_id>/subscriptions/",
        ClientServiceSubscriptionViewSet.as_view({"get": "list", "post": "create"}),
        name="client-subscriptions",
    ),
    path("", include(router.urls)),
]
