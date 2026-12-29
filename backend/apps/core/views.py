"""Core health check endpoints checking PostgreSQL, pgvector, and Redis."""
import redis
from django.conf import settings
from django.db import connection
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    """Unauthenticated readiness endpoint checking PostgreSQL, pgvector, and Redis."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request: Request) -> Response:
        db_ok = True
        pgvector_ok = True
        redis_ok = True

        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                if connection.vendor == "postgresql":
                    cursor.execute(
                        "SELECT 1 FROM pg_extension WHERE extname = 'vector'"
                    )
                    pgvector_ok = cursor.fetchone() is not None
        except Exception:
            db_ok = False
            pgvector_ok = False

        try:
            redis_client = redis.Redis.from_url(
                settings.REDIS_CACHE_URL,
                socket_connect_timeout=1,
                socket_timeout=1,
            )
            redis_ok = bool(redis_client.ping())
        except Exception:
            redis_ok = False

        all_healthy = db_ok and pgvector_ok and redis_ok
        http_status = (
            status.HTTP_200_OK
            if all_healthy
            else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        return Response(
            {
                "status": "ok" if all_healthy else "degraded",
                "service": "ca-practice-os-backend",
                "checks": {
                    "database": "ok" if db_ok else "error",
                    "pgvector": "ok" if pgvector_ok else "error",
                    "redis": "ok" if redis_ok else "error",
                },
            },
            status=http_status,
        )
