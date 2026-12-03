"""Consistent API response builders."""
from datetime import datetime, timezone
from typing import Any

from rest_framework import status
from rest_framework.response import Response


def success_response(
    data: Any = None,
    meta: dict[str, Any] | None = None,
    status_code: int = status.HTTP_200_OK,
) -> Response:
    """Wrap successful API payloads in a standardized envelope."""
    payload_meta = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **(meta or {}),
    }
    return Response(
        {
            "success": True,
            "data": data,
            "meta": payload_meta,
        },
        status=status_code,
    )


def error_response(
    code: str,
    message: str,
    details: Any = None,
    status_code: int = status.HTTP_400_BAD_REQUEST,
) -> Response:
    """Wrap error payloads in a standardized envelope."""
    return Response(
        {
            "success": False,
            "error": {
                "code": code,
                "message": message,
                "details": details if details is not None else {},
            },
        },
        status=status_code,
    )
