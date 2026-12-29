"""Business logic for authentication, JWT issuance, and TOTP MFA."""
from dataclasses import dataclass

import pyotp
from django.conf import settings
from django.contrib.auth import authenticate
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.exceptions import ApplicationError

from .models import TOTPDevice, User
from .selectors import get_totp_device_for_user, get_user_by_id

_MFA_SIGNER_SALT = "accounts.mfa.login_challenge"


@dataclass(frozen=True)
class TokenPair:
    access: str
    refresh: str


def issue_tokens_for_user(*, user: User, mfa_verified: bool = False) -> TokenPair:
    """Generate a SimpleJWT access/refresh pair with role metadata claims."""
    refresh = RefreshToken.for_user(user)
    refresh["email"] = user.email
    refresh["role"] = user.role
    refresh["mfa_verified"] = mfa_verified
    return TokenPair(access=str(refresh.access_token), refresh=str(refresh))


def create_mfa_challenge_token(*, user: User) -> str:
    """Create a short-lived signed token for completing step-2 TOTP login."""
    signer = TimestampSigner(salt=_MFA_SIGNER_SALT)
    return signer.sign(str(user.id))


@transaction.atomic
def authenticate_credentials(*, email: str, password: str) -> dict:
    """Validate email/password and either issue tokens or return an MFA challenge."""
    normalized_email = email.strip().lower()
    user = authenticate(username=normalized_email, password=password)
    if user is None or not user.is_active or user.is_deleted:
        raise ApplicationError(
            message="Invalid email or password.",
            code="INVALID_CREDENTIALS",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user.last_login = timezone.now()
    user.save(update_fields=["last_login"])

    if user.mfa_enabled:
        device = get_totp_device_for_user(user)
        if device is None or not device.is_confirmed:
            raise ApplicationError(
                message="MFA is enabled for this account, but no confirmed TOTP device exists.",
                code="MFA_DEVICE_MISSING",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        return {
            "mfa_required": True,
            "mfa_setup_required": False,
            "challenge_token": create_mfa_challenge_token(user=user),
            "user": user,
            "tokens": None,
        }

    tokens = issue_tokens_for_user(user=user, mfa_verified=False)
    return {
        "mfa_required": False,
        "mfa_setup_required": user.is_ca_staff and not user.mfa_enabled,
        "challenge_token": None,
        "user": user,
        "tokens": tokens,
    }


@transaction.atomic
def verify_mfa_login(*, challenge_token: str, code: str) -> dict:
    """Verify a signed MFA challenge token and TOTP code, then issue JWT tokens."""
    signer = TimestampSigner(salt=_MFA_SIGNER_SALT)
    try:
        user_id = signer.unsign(
            challenge_token,
            max_age=settings.MFA_CHALLENGE_MAX_AGE_SECONDS,
        )
    except SignatureExpired as exc:
        raise ApplicationError(
            message="MFA challenge expired. Please sign in again.",
            code="MFA_CHALLENGE_EXPIRED",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc
    except BadSignature as exc:
        raise ApplicationError(
            message="Invalid MFA challenge token.",
            code="INVALID_MFA_CHALLENGE",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc

    user = get_user_by_id(user_id)
    if user is None:
        raise ApplicationError(
            message="Account not found or inactive.",
            code="INVALID_MFA_CHALLENGE",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    device = get_totp_device_for_user(user)
    if device is None or not device.is_confirmed:
        raise ApplicationError(
            message="No confirmed TOTP device is configured.",
            code="MFA_NOT_CONFIGURED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if not device.verify_code(code):
        raise ApplicationError(
            message="Invalid or already used authenticator code.",
            code="INVALID_TOTP_CODE",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    tokens = issue_tokens_for_user(user=user, mfa_verified=True)
    return {
        "user": user,
        "tokens": tokens,
    }


@transaction.atomic
def refresh_access_token(*, raw_refresh_token: str | None) -> TokenPair:
    """Validate and rotate an HttpOnly cookie refresh token."""
    if not raw_refresh_token:
        raise ApplicationError(
            message="Refresh token cookie is missing.",
            code="REFRESH_TOKEN_MISSING",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    try:
        old_refresh = RefreshToken(raw_refresh_token)
        user_id = old_refresh.get("user_id")
        user = get_user_by_id(user_id) if user_id else None
        if user is None:
            raise ApplicationError(
                message="User associated with token is inactive or deleted.",
                code="INVALID_REFRESH_TOKEN",
                status_code=status.HTTP_401_UNAUTHORIZED,
            )

        mfa_verified = bool(old_refresh.get("mfa_verified", False))
        if settings.SIMPLE_JWT.get("ROTATE_REFRESH_TOKENS", False):
            if settings.SIMPLE_JWT.get("BLACKLIST_AFTER_ROTATION", False):
                old_refresh.blacklist()
            return issue_tokens_for_user(user=user, mfa_verified=mfa_verified)

        return TokenPair(access=str(old_refresh.access_token), refresh=raw_refresh_token)
    except TokenError as exc:
        raise ApplicationError(
            message="Refresh token is invalid or expired.",
            code="INVALID_REFRESH_TOKEN",
            status_code=status.HTTP_401_UNAUTHORIZED,
        ) from exc


@transaction.atomic
def revoke_refresh_token(*, raw_refresh_token: str | None) -> None:
    """Blacklist the current refresh token during logout if present and valid."""
    if not raw_refresh_token:
        return
    try:
        token = RefreshToken(raw_refresh_token)
        token.blacklist()
    except TokenError:
        # Clearing the cookie is sufficient if token already expired or blacklisted.
        return


@transaction.atomic
def initiate_totp_setup(*, user: User) -> dict:
    """Generate a fresh TOTP secret and provisioning URI for MFA enrollment."""
    if user.mfa_enabled:
        raise ApplicationError(
            message="TOTP MFA is already enabled on this account.",
            code="MFA_ALREADY_ENABLED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    secret = pyotp.random_base32()
    device = TOTPDevice.all_objects.filter(user=user).first()
    if device is None:
        device = TOTPDevice.objects.create(user=user, secret=secret, is_confirmed=False)
    else:
        device.secret = secret
        device.is_confirmed = False
        device.confirmed_at = None
        device.last_used_counter = None
        device.is_deleted = False
        device.deleted_at = None
        device.save()

    return {
        "secret": secret,
        "provisioning_uri": device.get_provisioning_uri(issuer_name=settings.TOTP_ISSUER_NAME),
    }


@transaction.atomic
def confirm_totp_setup(*, user: User, code: str) -> TOTPDevice:
    """Verify the first TOTP code and enable MFA on the user account."""
    device = get_totp_device_for_user(user)
    if device is None:
        raise ApplicationError(
            message="Initiate TOTP setup before confirming.",
            code="MFA_SETUP_NOT_STARTED",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    if not device.verify_code(code):
        raise ApplicationError(
            message="Invalid authenticator code.",
            code="INVALID_TOTP_CODE",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    device.is_confirmed = True
    device.confirmed_at = timezone.now()
    device.save(update_fields=["is_confirmed", "confirmed_at", "updated_at"])

    user.mfa_enabled = True
    user.save(update_fields=["mfa_enabled", "updated_at"])
    return device


@transaction.atomic
def disable_totp(*, user: User, password: str) -> None:
    """Disable TOTP MFA for client users after password confirmation."""
    if not user.check_password(password):
        raise ApplicationError(
            message="Password confirmation failed.",
            code="INVALID_PASSWORD",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if user.is_ca_staff:
        raise ApplicationError(
            message="TOTP MFA is mandatory for CA firm staff and cannot be self-disabled.",
            code="MFA_MANDATORY_FOR_STAFF",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    device = get_totp_device_for_user(user)
    if device is not None:
        device.delete()

    user.mfa_enabled = False
    user.save(update_fields=["mfa_enabled", "updated_at"])
