"""Standardized DRF error envelope and custom exceptions."""
from typing import Any

from django.core.exceptions import PermissionDenied
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler


class ApplicationError(APIException):
    """Domain/service-layer error with explicit machine-readable error code."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "An application error occurred."
    default_code = "APPLICATION_ERROR"

    def __init__(
        self,
        message: str | None = None,
        code: str | None = None,
        status_code: int | None = None,
        field_errors: dict[str, Any] | None = None,
    ) -> None:
        self.error_code = code or self.default_code
        self.field_errors = field_errors or {}
        if status_code is not None:
            self.status_code = status_code
        super().__init__(detail=message or self.default_detail, code=self.error_code)


def _extract_error_code(exc: Exception, response_status: int) -> str:
    if isinstance(exc, ApplicationError):
        return exc.error_code
    if hasattr(exc, "get_codes"):
        codes = exc.get_codes()
        if isinstance(codes, str):
            return codes.upper()
    if isinstance(exc, Http404):
        return "NOT_FOUND"
    if isinstance(exc, PermissionDenied):
        return "PERMISSION_DENIED"
    status_map = {
        400: "VALIDATION_ERROR",
        401: "AUTHENTICATION_FAILED",
        403: "PERMISSION_DENIED",
        404: "NOT_FOUND",
        405: "METHOD_NOT_ALLOWED",
        429: "RATE_LIMITED",
    }
    return status_map.get(response_status, "API_ERROR")


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Format all DRF exceptions into {"code", "message", "field_errors"}."""
    response = exception_handler(exc, context)
    if response is None:
        return None

    code = _extract_error_code(exc, response.status_code)
    field_errors: dict[str, Any] = {}
    message = "Request failed."

    if isinstance(exc, ApplicationError):
        message = str(exc.detail)
        field_errors = exc.field_errors
    elif isinstance(exc, ValidationError):
        message = "Validation failed."
        if isinstance(response.data, dict):
            field_errors = response.data
            if "non_field_errors" in response.data and len(response.data) == 1:
                first_err = response.data["non_field_errors"]
                message = str(first_err[0]) if isinstance(first_err, list) and first_err else str(first_err)
        elif isinstance(response.data, list):
            field_errors = {"non_field_errors": response.data}
            if response.data:
                message = str(response.data[0])
    elif isinstance(response.data, dict):
        if "detail" in response.data:
            message = str(response.data["detail"])
        else:
            field_errors = response.data
    elif isinstance(response.data, list) and response.data:
        message = str(response.data[0])

    response.data = {
        "code": code,
        "message": message,
        "field_errors": field_errors,
    }
    return response
