"""Selectors for public firm profile."""
from typing import Any

from .models import FirmProfile


def get_published_firm_profile() -> dict[str, Any]:
    """Return the active DB-configured FirmProfile or an unseeded placeholder."""
    profile = FirmProfile.objects.filter(is_published=True).first()
    if profile is not None:
        return {
            "id": str(profile.id),
            "firm_name": profile.firm_name,
            "tagline": profile.tagline,
            "about_summary": profile.about_summary,
            "icai_registration_no": profile.icai_registration_no,
            "icai_disclaimer": profile.icai_disclaimer,
            "practice_areas": profile.practice_areas_json,
            "office_cities": profile.office_cities_json,
            "contact_email": profile.contact_email,
            "contact_phone": profile.contact_phone,
        }

    # TODO(CA-VALIDATION): Seed FirmProfile via admin with ICAI-approved copy & disclaimer.
    return {
        "id": None,
        "firm_name": "CA PracticeOS Demo Firm",
        "tagline": "Chartered Accountants",
        "about_summary": "Informational practice profile pending firm configuration.",
        "icai_registration_no": "",
        "icai_disclaimer": (
            "As per ICAI guidelines, this website is solely for informational purposes "
            "and does not constitute solicitation or advertisement."
        ),
        "practice_areas": [],
        "office_cities": [],
        "contact_email": "",
        "contact_phone": "",
    }
