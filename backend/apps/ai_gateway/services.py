"""Factory and telemetry service for model-agnostic AI calls."""
from decimal import Decimal

from django.conf import settings
from django.db import transaction

from apps.clients.models import ClientOrganization

from .adapters import GeminiProvider, MockAIProvider
from .models import AIUsageLog


def get_ai_provider() -> MockAIProvider | GeminiProvider:
    """Resolve active AI provider from settings.AI_PROVIDER ('mock' or 'gemini')."""
    mode = getattr(settings, "AI_PROVIDER", "mock").strip().lower()
    if mode == "gemini":
        return GeminiProvider()
    return MockAIProvider()


def estimate_cost_inr(*, provider: str, input_tokens: int, output_tokens: int) -> Decimal:
    """Compute approximate INR cost telemetry using Decimal arithmetic."""
    if provider == "mock":
        return Decimal("0.00")
    in_cost = (Decimal(input_tokens) / Decimal("1000000")) * Decimal("6.50")
    out_cost = (Decimal(output_tokens) / Decimal("1000000")) * Decimal("26.00")
    return (in_cost + out_cost).quantize(Decimal("0.01"))


@transaction.atomic
def log_ai_usage(
    *,
    feature: str,
    provider: str,
    model_name: str,
    input_tokens: int,
    output_tokens: int,
    latency_ms: int,
    client_org: ClientOrganization | None = None,
    client_org_id: str | None = None,
    estimated_cost_inr: Decimal | None = None,
) -> AIUsageLog:
    """Persist AI token, latency, and estimated INR cost telemetry."""
    cost = (
        estimated_cost_inr
        if estimated_cost_inr is not None
        else estimate_cost_inr(
            provider=provider,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )
    )
    return AIUsageLog.objects.create(
        client_org=client_org,
        client_org_id=client_org_id if client_org is None else client_org.id,
        feature=feature,
        provider=provider,
        model_name=model_name,
        input_tokens=max(0, input_tokens),
        output_tokens=max(0, output_tokens),
        latency_ms=max(0, latency_ms),
        estimated_cost_inr=cost,
    )
