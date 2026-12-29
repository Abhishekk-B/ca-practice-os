"""Tests for accounts User roles, JWT HttpOnly cookie auth, RBAC, and TOTP MFA."""
import pyotp
import pytest
from django.conf import settings
from django.urls import reverse
from rest_framework.test import APIClient, APIRequestFactory

from apps.accounts.models import TOTPDevice, User, UserRole
from apps.accounts.permissions import (
    IsCAStaff,
    IsClientUser,
    IsManagerOrAbove,
    IsManagingPartner,
    IsPartnerOrAbove,
)


@pytest.mark.django_db
def test_user_role_classification() -> None:
    staff = User.objects.create_user(
        email="article@firm.in",
        password="StrongPassword123!",
        full_name="Priya Sharma",
        role=UserRole.ARTICLE_ASSISTANT,
    )
    client_user = User.objects.create_user(
        email="cfo@client.in",
        password="StrongPassword123!",
        full_name="Rohan Kapoor",
        role=UserRole.CLIENT_ADMIN,
    )

    assert staff.is_ca_staff is True
    assert staff.is_client_user is False
    assert staff.mfa_required is True

    assert client_user.is_ca_staff is False
    assert client_user.is_client_user is True
    assert client_user.mfa_required is False


@pytest.mark.django_db
def test_jwt_login_refresh_cookie_and_logout() -> None:
    User.objects.create_user(
        email="client@acme.in",
        password="StrongPassword123!",
        full_name="Acme Director",
        role=UserRole.CLIENT_ADMIN,
    )
    client = APIClient()

    # Login sets HttpOnly refresh cookie and does NOT expose refresh in JSON body
    login_resp = client.post(
        reverse("accounts:login"),
        {"email": "client@acme.in", "password": "StrongPassword123!"},
        format="json",
    )
    assert login_resp.status_code == 200
    assert "access" in login_resp.data
    assert "refresh" not in login_resp.data
    assert login_resp.data["user"]["role"] == UserRole.CLIENT_ADMIN

    cookie_name = settings.JWT_REFRESH_COOKIE_NAME
    assert cookie_name in login_resp.cookies
    cookie = login_resp.cookies[cookie_name]
    assert cookie["httponly"] is True
    assert cookie["samesite"] == "Strict"

    # Authenticated /me succeeds with Bearer access token
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_resp.data['access']}")
    me_resp = client.get(reverse("accounts:me"))
    assert me_resp.status_code == 200
    assert me_resp.data["email"] == "client@acme.in"

    # Refresh rotates cookie and returns new access token
    old_refresh = cookie.value
    refresh_resp = client.post(reverse("accounts:token-refresh"))
    assert refresh_resp.status_code == 200
    assert "access" in refresh_resp.data
    new_refresh = refresh_resp.cookies[cookie_name].value
    assert new_refresh != old_refresh

    # Logout blacklists refresh token and clears cookie
    logout_resp = client.post(reverse("accounts:logout"))
    assert logout_resp.status_code == 200
    assert logout_resp.cookies[cookie_name].value == ""

    # Refreshing after logout fails
    post_logout_refresh = client.post(reverse("accounts:token-refresh"))
    assert post_logout_refresh.status_code == 401


@pytest.mark.django_db
def test_soft_deleted_user_cannot_login() -> None:
    user = User.objects.create_user(
        email="deleted@firm.in",
        password="StrongPassword123!",
        full_name="Former Staff",
        role=UserRole.MANAGER,
    )
    user.delete()

    client = APIClient()
    resp = client.post(
        reverse("accounts:login"),
        {"email": "deleted@firm.in", "password": "StrongPassword123!"},
        format="json",
    )
    assert resp.status_code == 401
    assert resp.data["code"] == "INVALID_CREDENTIALS"


@pytest.mark.django_db
def test_totp_mfa_enrollment_login_and_staff_lock() -> None:
    staff = User.objects.create_user(
        email="partner@firm.in",
        password="StrongPassword123!",
        full_name="CA Partner",
        role=UserRole.PARTNER,
    )
    client = APIClient()

    # Initial CA staff login flags mfa_setup_required=True
    login_resp = client.post(
        reverse("accounts:login"),
        {"email": "partner@firm.in", "password": "StrongPassword123!"},
        format="json",
    )
    assert login_resp.status_code == 200
    assert login_resp.data["mfa_setup_required"] is True
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {login_resp.data['access']}")

    # Initiate TOTP setup
    setup_resp = client.post(reverse("accounts:mfa-setup"))
    assert setup_resp.status_code == 200
    secret = setup_resp.data["secret"]
    assert setup_resp.data["provisioning_uri"].startswith("otpauth://totp/")

    # Invalid code fails confirmation
    bad_confirm = client.post(
        reverse("accounts:mfa-confirm"),
        {"code": "000000"},
        format="json",
    )
    assert bad_confirm.status_code == 400
    assert bad_confirm.data["code"] == "INVALID_TOTP_CODE"

    # Valid code confirms MFA
    totp = pyotp.TOTP(secret)
    valid_code = totp.now()
    confirm_resp = client.post(
        reverse("accounts:mfa-confirm"),
        {"code": valid_code},
        format="json",
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.data["mfa_enabled"] is True

    # Replay of the exact same TOTP time-step code is rejected
    staff.refresh_from_db()
    device = TOTPDevice.objects.get(user=staff)
    assert device.verify_code(valid_code) is False

    # CA staff cannot self-disable MFA
    disable_resp = client.post(
        reverse("accounts:mfa-disable"),
        {"password": "StrongPassword123!"},
        format="json",
    )
    assert disable_resp.status_code == 403
    assert disable_resp.data["code"] == "MFA_MANDATORY_FOR_STAFF"

    # Subsequent login requires MFA challenge step
    client.credentials()
    step1_resp = client.post(
        reverse("accounts:login"),
        {"email": "partner@firm.in", "password": "StrongPassword123!"},
        format="json",
    )
    assert step1_resp.status_code == 200
    assert step1_resp.data["mfa_required"] is True
    assert "access" not in step1_resp.data
    challenge_token = step1_resp.data["challenge_token"]

    # Simulate next TOTP window counter so replay guard permits a fresh code
    device.last_used_counter = (device.last_used_counter or 0) - 2
    device.save(update_fields=["last_used_counter"])
    fresh_code = totp.now()

    step2_resp = client.post(
        reverse("accounts:mfa-login-verify"),
        {"challenge_token": challenge_token, "code": fresh_code},
        format="json",
    )
    assert step2_resp.status_code == 200
    assert "access" in step2_resp.data
    assert settings.JWT_REFRESH_COOKIE_NAME in step2_resp.cookies


@pytest.mark.django_db
def test_client_user_can_disable_totp() -> None:
    client_user = User.objects.create_user(
        email="owner@msme.in",
        password="StrongPassword123!",
        full_name="MSME Owner",
        role=UserRole.CLIENT_ADMIN,
    )
    client = APIClient()
    client.force_authenticate(user=client_user)

    setup_resp = client.post(reverse("accounts:mfa-setup"))
    code = pyotp.TOTP(setup_resp.data["secret"]).now()
    confirm_resp = client.post(reverse("accounts:mfa-confirm"), {"code": code}, format="json")
    assert confirm_resp.status_code == 200

    disable_resp = client.post(
        reverse("accounts:mfa-disable"),
        {"password": "StrongPassword123!"},
        format="json",
    )
    assert disable_resp.status_code == 200
    assert disable_resp.data["mfa_enabled"] is False


@pytest.mark.django_db
def test_rbac_permission_classes() -> None:
    factory = APIRequestFactory()
    managing_partner = User.objects.create_user(
        email="mp@firm.in", password="Password123!", full_name="MP", role=UserRole.MANAGING_PARTNER
    )
    manager = User.objects.create_user(
        email="mgr@firm.in", password="Password123!", full_name="Mgr", role=UserRole.MANAGER
    )
    client_acc = User.objects.create_user(
        email="acc@client.in", password="Password123!", full_name="Acc", role=UserRole.CLIENT_ACCOUNTANT
    )

    req_mp = factory.get("/")
    req_mp.user = managing_partner
    req_mgr = factory.get("/")
    req_mgr.user = manager
    req_cli = factory.get("/")
    req_cli.user = client_acc

    assert IsCAStaff().has_permission(req_mp, None) is True
    assert IsCAStaff().has_permission(req_mgr, None) is True
    assert IsCAStaff().has_permission(req_cli, None) is False

    assert IsClientUser().has_permission(req_cli, None) is True
    assert IsClientUser().has_permission(req_mgr, None) is False

    assert IsManagingPartner().has_permission(req_mp, None) is True
    assert IsManagingPartner().has_permission(req_mgr, None) is False
    assert IsPartnerOrAbove().has_permission(req_mgr, None) is False
    assert IsManagerOrAbove().has_permission(req_mgr, None) is True
