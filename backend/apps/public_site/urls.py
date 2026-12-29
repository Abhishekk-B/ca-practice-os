from django.urls import path

from .views import FirmProfileView, PublicInquiryCreateView

app_name = "public_site"

urlpatterns = [
    path("firm-profile/", FirmProfileView.as_view(), name="firm-profile"),
    path("inquiries/", PublicInquiryCreateView.as_view(), name="inquiries"),
]
