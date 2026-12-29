"""DB-configurable firm profile for the public CA portfolio site."""
from django.db import models

from apps.core.models import BaseModel


class FirmProfile(BaseModel):
    """Publicly displayed firm profile and ICAI compliance metadata."""

    # TODO(CA-VALIDATION): Verify firm name, practice area wording, and ICAI disclaimer
    # against current ICAI Website Guidelines (push vs pull model; no solicitation).
    firm_name = models.CharField(max_length=255)
    tagline = models.CharField(max_length=255, blank=True, default="")
    about_summary = models.TextField(blank=True, default="")
    icai_registration_no = models.CharField(max_length=64, blank=True, default="")
    icai_disclaimer = models.TextField(blank=True, default="")
    practice_areas_json = models.JSONField(default=list, blank=True)
    office_cities_json = models.JSONField(default=list, blank=True)
    contact_email = models.EmailField(blank=True, default="")
    contact_phone = models.CharField(max_length=20, blank=True, default="")
    is_published = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.firm_name
