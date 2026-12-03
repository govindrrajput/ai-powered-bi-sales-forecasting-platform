"""Health check endpoint verifying database and service readiness."""
import logging

from django.conf import settings
from django.db import connections
from django.db.utils import OperationalError
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from common.responses import error_response, success_response

logger = logging.getLogger(__name__)


class HealthCheckView(APIView):
    """Public health endpoint for load balancers, Docker, and readiness checks."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="Health Check",
        description="Checks database connectivity and reports service readiness.",
        responses={200: dict, 503: dict},
        tags=["System"],
    )
    def get(self, request: Request) -> Response:
        db_ok = True
        try:
            with connections["default"].cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except OperationalError as exc:
            logger.error("Health check database failure: %s", exc)
            db_ok = False

        payload = {
            "status": "healthy" if db_ok else "unhealthy",
            "database": "connected" if db_ok else "disconnected",
            "celery_eager_mode": bool(getattr(settings, "CELERY_TASK_ALWAYS_EAGER", False)),
            "version": "1.0.0",
        }

        if not db_ok:
            return error_response(
                code="service_unavailable",
                message="Database dependency is unavailable.",
                details=payload,
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return success_response(data=payload)
