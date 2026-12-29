from django.urls import path

from .views import AssistantQueryView

app_name = "rag_assistant"

urlpatterns = [
    path(
        "clients/<uuid:client_id>/assistant/query/",
        AssistantQueryView.as_view(),
        name="client-assistant-query",
    ),
]
