from django.urls import path

from .views import (
    LoginView,
    LogoutView,
    MeView,
    MFALoginVerifyView,
    TokenRefreshCookieView,
    TOTPConfirmView,
    TOTPDisableView,
    TOTPSetupView,
)

app_name = "accounts"

urlpatterns = [
    path("login/", LoginView.as_view(), name="login"),
    path("mfa/login-verify/", MFALoginVerifyView.as_view(), name="mfa-login-verify"),
    path("refresh/", TokenRefreshCookieView.as_view(), name="token-refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", MeView.as_view(), name="me"),
    path("mfa/setup/", TOTPSetupView.as_view(), name="mfa-setup"),
    path("mfa/confirm/", TOTPConfirmView.as_view(), name="mfa-confirm"),
    path("mfa/disable/", TOTPDisableView.as_view(), name="mfa-disable"),
]
