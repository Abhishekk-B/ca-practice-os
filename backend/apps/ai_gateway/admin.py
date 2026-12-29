from django.contrib import admin

from .models import AIUsageLog


@admin.register(AIUsageLog)
class AIUsageLogAdmin(admin.ModelAdmin):
    list_display = ("feature", "client_org", "provider", "model_name", "input_tokens", "output_tokens", "latency_ms", "estimated_cost_inr")
    list_filter = ("feature", "provider")
