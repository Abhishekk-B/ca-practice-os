"""Read-only selectors for accounts."""
from uuid import UUID

from .models import TOTPDevice, User


def get_user_by_id(user_id: str | UUID) -> User | None:
    """Return an active, non-deleted user by UUID."""
    return User.objects.filter(id=user_id, is_active=True).first()


def get_user_by_email(email: str) -> User | None:
    """Return an active, non-deleted user by normalized email."""
    return User.objects.filter(email=email.strip().lower(), is_active=True).first()


def get_totp_device_for_user(user: User) -> TOTPDevice | None:
    """Return the active TOTP device for a user if one exists."""
    return TOTPDevice.objects.filter(user=user).first()
