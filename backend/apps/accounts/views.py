"""Thin authentication and TOTP MFA views."""
from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .cookies import clear_refresh_cookie, set_refresh_cookie
from .serializers import (
    LoginSerializer,
    MFALoginVerifySerializer,
    TOTPConfirmSerializer,
    TOTPDisableSerializer,
    UserMeSerializer,
)


class LoginView(APIView):
    """Authenticate credentials; returns access token + HttpOnly refresh cookie or MFA challenge."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = services.authenticate_credentials(
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )

        if result["mfa_required"]:
            return Response(
                {
                    "mfa_required": True,
                    "mfa_setup_required": False,
                    "challenge_token": result["challenge_token"],
                },
                status=status.HTTP_200_OK,
            )

        tokens = result["tokens"]
        response = Response(
            {
                "mfa_required": False,
                "mfa_setup_required": result["mfa_setup_required"],
                "access": tokens.access,
                "user": UserMeSerializer(result["user"]).data,
            },
            status=status.HTTP_200_OK,
        )
        set_refresh_cookie(response, tokens.refresh)
        return response


class MFALoginVerifyView(APIView):
    """Complete step-2 TOTP MFA login using challenge token and 6-digit code."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request: Request) -> Response:
        serializer = MFALoginVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = services.verify_mfa_login(
            challenge_token=serializer.validated_data["challenge_token"],
            code=serializer.validated_data["code"],
        )
        tokens = result["tokens"]
        response = Response(
            {
                "mfa_required": False,
                "mfa_setup_required": False,
                "access": tokens.access,
                "user": UserMeSerializer(result["user"]).data,
            },
            status=status.HTTP_200_OK,
        )
        set_refresh_cookie(response, tokens.refresh)
        return response


class TokenRefreshCookieView(APIView):
    """Rotate refresh token from HttpOnly cookie and return a fresh access token."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request: Request) -> Response:
        raw_refresh = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
        tokens = services.refresh_access_token(raw_refresh_token=raw_refresh)

        response = Response({"access": tokens.access}, status=status.HTTP_200_OK)
        set_refresh_cookie(response, tokens.refresh)
        return response


class LogoutView(APIView):
    """Revoke refresh cookie token and clear the HttpOnly cookie."""

    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        raw_refresh = request.COOKIES.get(settings.JWT_REFRESH_COOKIE_NAME)
        services.revoke_refresh_token(raw_refresh_token=raw_refresh)

        response = Response({"detail": "Logged out."}, status=status.HTTP_200_OK)
        clear_refresh_cookie(response)
        return response


class MeView(APIView):
    """Return the currently authenticated user's profile and role metadata."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        return Response(UserMeSerializer(request.user).data, status=status.HTTP_200_OK)


class TOTPSetupView(APIView):
    """Initiate TOTP MFA setup for the authenticated user."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        payload = services.initiate_totp_setup(user=request.user)
        return Response(payload, status=status.HTTP_200_OK)


class TOTPConfirmView(APIView):
    """Confirm TOTP setup with a valid 6-digit authenticator code."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        serializer = TOTPConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.confirm_totp_setup(user=request.user, code=serializer.validated_data["code"])
        return Response(
            {
                "mfa_enabled": True,
                "user": UserMeSerializer(request.user).data,
            },
            status=status.HTTP_200_OK,
        )


class TOTPDisableView(APIView):
    """Disable TOTP MFA for non-staff users after password confirmation."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        serializer = TOTPDisableSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.disable_totp(user=request.user, password=serializer.validated_data["password"])
        return Response(
            {
                "mfa_enabled": False,
                "user": UserMeSerializer(request.user).data,
            },
            status=status.HTTP_200_OK,
        )
