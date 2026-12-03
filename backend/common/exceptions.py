"""Centralized DRF exception handling and domain exception classes."""
import logging
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


class BusinessLogicError(APIException):
    """Domain-level error raised by service layer operations."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "A business rule validation failed."
    default_code = "business_logic_error"


class InsufficientStockError(BusinessLogicError):
    """Raised when an order or stock-out exceeds available inventory."""

    status_code = status.HTTP_409_CONFLICT
    default_detail = "Insufficient stock available for this operation."
    default_code = "insufficient_stock"


class TenantIsolationError(APIException):
    """Raised when attempting cross-organization data access."""

    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Cross-organization access is forbidden."
    default_code = "tenant_isolation_violation"


def _extract_code_and_message(response: Response, exc: Exception) -> tuple[str, str, Any]:
    data = response.data
    code = getattr(exc, "default_code", "api_error")
    if isinstance(data, dict):
        if "detail" in data:
            detail = data["detail"]
            code = getattr(detail, "code", code)
            return str(code), str(detail), {}
        return str(code), "Validation or request error.", data
    if isinstance(data, list):
        return str(code), "Request validation error.", {"errors": data}
    return str(code), str(data), {}


def custom_exception_handler(exc: Exception, context: dict[str, Any]) -> Response:
    """Normalize DRF, Django, and database exceptions into standard error JSON."""
    if isinstance(exc, DjangoValidationError):
        details = exc.message_dict if hasattr(exc, "message_dict") else {"errors": exc.messages}
        return Response(
            {
                "success": False,
                "error": {
                    "code": "validation_error",
                    "message": "Invalid input provided.",
                    "details": details,
                },
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if isinstance(exc, IntegrityError):
        logger.warning("Database integrity error: %s", exc)
        return Response(
            {
                "success": False,
                "error": {
                    "code": "integrity_error",
                    "message": "Operation violates a data uniqueness or integrity constraint.",
                    "details": {},
                },
            },
            status=status.HTTP_409_CONFLICT,
        )

    response = exception_handler(exc, context)
    if response is not None:
        if isinstance(exc, Http404):
            code, message, details = "not_found", "Requested resource was not found.", {}
        else:
            code, message, details = _extract_code_and_message(response, exc)
        response.data = {
            "success": False,
            "error": {
                "code": code,
                "message": message,
                "details": details,
            },
        }
        return response

    logger.exception("Unhandled exception in API request", exc_info=exc)
    return Response(
        {
            "success": False,
            "error": {
                "code": "internal_server_error",
                "message": "An unexpected internal error occurred.",
                "details": {},
            },
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
