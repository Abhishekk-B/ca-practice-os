"""Custom DRF throttle classes for public endpoints."""
from rest_framework.throttling import AnonRateThrottle


class PublicInquiryAnonThrottle(AnonRateThrottle):
    """Rate-limit anonymous public inquiry submissions to prevent spam/abuse."""

    scope = "public_inquiry"
