"""Tests for organization management and role-based tenant restrictions."""
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleCode
from apps.accounts.services import issue_jwt_tokens, register_organization_and_admin

User = get_user_model()


@pytest.mark.django_db
def test_organization_access_controls() -> None:
    admin_user, admin_tokens = register_organization_and_admin(
        organization_name="Northwind Traders",
        email="nw@admin.test",
        password="NorthwindPass123!",
        first_name="Nora",
        last_name="Admin",
    )
    org_id = str(admin_user.organization_id)

    admin_client = APIClient()
    admin_client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_tokens['access']}")

    # Company Admin cannot list all organizations or create a new one
    assert admin_client.get(reverse("organization-list")).status_code == status.HTTP_403_FORBIDDEN
    assert (
        admin_client.post(reverse("organization-list"), {"name": "Rogue Org"}, format="json").status_code
        == status.HTTP_403_FORBIDDEN
    )

    # Company Admin can view and update current organization
    cur_resp = admin_client.get(reverse("organization-current"))
    assert cur_resp.status_code == status.HTTP_200_OK
    assert cur_resp.json()["data"]["id"] == org_id

    upd_resp = admin_client.patch(
        reverse("organization-current"),
        {"currency": "EUR", "phone": "+1-555-0100"},
        format="json",
    )
    assert upd_resp.status_code == status.HTTP_200_OK
    assert upd_resp.json()["data"]["currency"] == "EUR"

    # Super Admin can list and create organizations
    super_user = User.objects.create_superuser(
        email="root@platform.test",
        password="SuperSecretPassword123!",
        first_name="Root",
        last_name="Admin",
    )
    super_tokens = issue_jwt_tokens(super_user)
    super_client = APIClient()
    super_client.credentials(HTTP_AUTHORIZATION=f"Bearer {super_tokens['access']}")

    create_resp = super_client.post(
        reverse("organization-list"),
        {"name": "Contoso Analytics", "currency": "GBP"},
        format="json",
    )
    assert create_resp.status_code == status.HTTP_201_CREATED
    list_resp = super_client.get(reverse("organization-list"))
    assert list_resp.status_code == status.HTTP_200_OK
    assert len(list_resp.json()["data"]) == 2
    assert RoleCode.SUPER_ADMIN in super_user.get_role_codes()
