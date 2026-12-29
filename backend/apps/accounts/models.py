"""Custom User model, RBAC roles, and TOTP MFA device."""
import time
from typing import Any

import pyotp
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models

from apps.core.models import AllObjectsManager, BaseModel, SoftDeleteQuerySet


class UserRole(models.TextChoices):
    """Platform-wide RBAC roles for CA staff and client portal users."""

    MANAGING_PARTNER = "MANAGING_PARTNER", "Managing Partner"
    PARTNER = "PARTNER", "Partner"
    MANAGER = "MANAGER", "Manager"
    ARTICLE_ASSISTANT = "ARTICLE_ASSISTANT", "Article Assistant"
    BILLING_ADMIN = "BILLING_ADMIN", "Billing Admin"
    CLIENT_ADMIN = "CLIENT_ADMIN", "Client Admin"
    CLIENT_ACCOUNTANT = "CLIENT_ACCOUNTANT", "Client Accountant"


CA_STAFF_ROLES = frozenset(
    {
        UserRole.MANAGING_PARTNER,
        UserRole.PARTNER,
        UserRole.MANAGER,
        UserRole.ARTICLE_ASSISTANT,
        UserRole.BILLING_ADMIN,
    }
)

CLIENT_ROLES = frozenset(
    {
        UserRole.CLIENT_ADMIN,
        UserRole.CLIENT_ACCOUNTANT,
    }
)


class UserManager(BaseUserManager):
    """Custom manager with email login and soft-delete filtering."""

    def get_queryset(self) -> SoftDeleteQuerySet:
        return SoftDeleteQuerySet(self.model, using=self._db).filter(is_deleted=False)

    def create_user(self, email: str, password: str | None = None, **extra_fields: Any) -> "User":
        if not email:
            raise ValueError("An email address is required.")
        normalized_email = self.normalize_email(email).lower()
        extra_fields.setdefault("role", UserRole.CLIENT_ADMIN)
        user = self.model(email=normalized_email, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str | None = None, **extra_fields: Any) -> "User":
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("role", UserRole.MANAGING_PARTNER)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")
        return self.create_user(email=email, password=password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin, BaseModel):
    """Primary user model supporting CA firm staff and client portal users."""

    email = models.EmailField(unique=True, max_length=255)
    full_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, blank=True, default="")
    role = models.CharField(
        max_length=32,
        choices=UserRole.choices,
        default=UserRole.CLIENT_ADMIN,
        db_index=True,
    )
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    mfa_enabled = models.BooleanField(default=False)

    objects = UserManager()
    all_objects = AllObjectsManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["role", "is_active"]),
        ]

    def __str__(self) -> str:
        return f"{self.full_name} <{self.email}> ({self.role})"

    @property
    def is_ca_staff(self) -> bool:
        return self.role in CA_STAFF_ROLES

    @property
    def is_client_user(self) -> bool:
        return self.role in CLIENT_ROLES

    @property
    def mfa_required(self) -> bool:
        """CA staff are required by security policy to enforce TOTP MFA."""
        return self.is_ca_staff or self.mfa_enabled


class TOTPDevice(BaseModel):
    """TOTP authenticator device linked to a User for MFA verification."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="totp_device",
    )
    # TODO(SECURITY-KMS): Encrypt secret at rest via envelope KMS/Fernet in production.
    secret = models.CharField(max_length=64)
    is_confirmed = models.BooleanField(default=False)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    last_used_counter = models.BigIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        status_label = "confirmed" if self.is_confirmed else "pending"
        return f"TOTPDevice({self.user.email}, {status_label})"

    def get_provisioning_uri(self, issuer_name: str = "CA PracticeOS") -> str:
        totp = pyotp.TOTP(self.secret)
        return totp.provisioning_uri(name=self.user.email, issuer_name=issuer_name)

    def verify_code(self, code: str, valid_window: int = 1) -> bool:
        """Verify a 6-digit TOTP code while rejecting replayed time-step counters."""
        cleaned = (code or "").strip().replace(" ", "")
        if not cleaned.isdigit() or len(cleaned) != 6:
            return False

        totp = pyotp.TOTP(self.secret)
        current_counter = int(time.time() // totp.interval)

        for offset in range(-valid_window, valid_window + 1):
            candidate_counter = current_counter + offset
            if self.last_used_counter is not None and candidate_counter <= self.last_used_counter:
                continue
            if totp.at(candidate_counter * totp.interval) == cleaned:
                self.last_used_counter = candidate_counter
                self.save(update_fields=["last_used_counter", "updated_at"])
                return True
        return False
