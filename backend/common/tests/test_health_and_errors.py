"""Phase 1 tests for health check, OpenAPI schema, and centralized error handling."""
import pytest
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from common.exceptions import BusinessLogicError, custom_exception_handler


@pytest.mark.django_db
def test_health_check_returns_200_and_standard_envelope() -> None:
    client = APIClient()
    response = client.get(reverse("health-check"))
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["success"] is True
    assert body["data"]["status"] == "healthy"
    assert body["data"]["database"] == "connected"
    assert "timestamp" in body["meta"]


@pytest.mark.django_db
def test_openapi_schema_and_swagger_ui_available() -> None:
    client = APIClient()
    schema_resp = client.get(reverse("openapi-schema"))
    assert schema_resp.status_code == status.HTTP_200_OK
    docs_resp = client.get(reverse("swagger-ui"))
    assert docs_resp.status_code == status.HTTP_200_OK


def test_custom_exception_handler_formats_django_validation_and_integrity_errors() -> None:
    val_resp = custom_exception_handler(DjangoValidationError({"email": ["Invalid email."]}), {})
    assert val_resp.status_code == status.HTTP_400_BAD_REQUEST
    assert val_resp.data["success"] is False
    assert val_resp.data["error"]["code"] == "validation_error"

    int_resp = custom_exception_handler(IntegrityError("duplicate key"), {})
    assert int_resp.status_code == status.HTTP_409_CONFLICT
    assert int_resp.data["success"] is False
    assert int_resp.data["error"]["code"] == "integrity_error"

    biz_resp = custom_exception_handler(BusinessLogicError("Cannot confirm empty order."), {})
    assert biz_resp.status_code == status.HTTP_400_BAD_REQUEST
    assert biz_resp.data["success"] is False
    assert biz_resp.data["error"]["code"] == "business_logic_error"
