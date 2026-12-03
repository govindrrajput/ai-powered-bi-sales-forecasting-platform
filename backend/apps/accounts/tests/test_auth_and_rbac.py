"""Comprehensive tests for authentication, RBAC permissions, password reset, and tenant isolation."""
import re

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import Role, RoleCode
from apps.audit.models import AuditLog

User = get_user_model()


def _register_org(client: APIClient, org_name: str, email: str, password: str = "StrongPass123!") -> dict:
    response = client.post(
        reverse("auth-register"),
        {
            "organization_name": org_name,
            "email": email,
            "password": password,
            "first_name": "Admin",
            "last_name": "User",
            "currency": "USD",
        },
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED
    return response.json()["data"]


@pytest.mark.django_db
def test_default_roles_seeded_by_migration() -> None:
    codes = set(Role.objects.values_list("code", flat=True))
    assert codes == {
        RoleCode.SUPER_ADMIN,
        RoleCode.COMPANY_ADMIN,
        RoleCode.MANAGER,
        RoleCode.EMPLOYEE,
        RoleCode.BUSINESS_ANALYST,
    }


@pytest.mark.django_db
def test_register_login_refresh_logout_and_profile_flow() -> None:
    client = APIClient()
    reg_data = _register_org(client, "Acme Retail", "admin@acme.test")
    assert reg_data["user"]["roles"] == [RoleCode.COMPANY_ADMIN]
    assert reg_data["user"]["organization_name"] == "Acme Retail"

    # Login
    login_resp = client.post(
        reverse("auth-login"),
        {"email": "admin@acme.test", "password": "StrongPass123!"},
        format="json",
    )
    assert login_resp.status_code == status.HTTP_200_OK
    tokens = login_resp.json()["data"]["tokens"]

    # Profile GET & PATCH
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    me_resp = client.get(reverse("auth-me"))
    assert me_resp.status_code == status.HTTP_200_OK
    assert me_resp.json()["data"]["email"] == "admin@acme.test"

    patch_resp = client.patch(reverse("auth-me"), {"job_title": "VP Operations"}, format="json")
    assert patch_resp.status_code == status.HTTP_200_OK
    assert patch_resp.json()["data"]["job_title"] == "VP Operations"

    # Refresh token
    refresh_resp = client.post(reverse("auth-refresh"), {"refresh": tokens["refresh"]}, format="json")
    assert refresh_resp.status_code == status.HTTP_200_OK
    new_refresh = refresh_resp.json()["data"]["refresh"]

    # Logout blacklists refresh token
    logout_resp = client.post(reverse("auth-logout"), {"refresh": new_refresh}, format="json")
    assert logout_resp.status_code == status.HTTP_200_OK

    reused_resp = client.post(reverse("auth-refresh"), {"refresh": new_refresh}, format="json")
    assert reused_resp.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_invalid_login_and_inactive_org_rejected() -> None:
    client = APIClient()
    data = _register_org(client, "Beta Corp", "beta@corp.test")

    bad_pw = client.post(
        reverse("auth-login"),
        {"email": "beta@corp.test", "password": "WrongPassword!"},
        format="json",
    )
    assert bad_pw.status_code == status.HTTP_401_UNAUTHORIZED

    user = User.objects.get(id=data["user"]["id"])
    user.organization.is_active = False
    user.organization.save(update_fields=["is_active"])

    inactive_org_login = client.post(
        reverse("auth-login"),
        {"email": "beta@corp.test", "password": "StrongPass123!"},
        format="json",
    )
    assert inactive_org_login.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_password_reset_and_change_password_flow() -> None:
    client = APIClient()
    _register_org(client, "Gamma Co", "gamma@co.test")

    # Unknown email returns generic 200 without sending email
    unknown_resp = client.post(
        reverse("auth-password-reset"),
        {"email": "nobody@co.test"},
        format="json",
    )
    assert unknown_resp.status_code == status.HTTP_200_OK
    assert len(mail.outbox) == 0

    # Valid email sends reset email
    reset_resp = client.post(
        reverse("auth-password-reset"),
        {"email": "gamma@co.test"},
        format="json",
    )
    assert reset_resp.status_code == status.HTTP_200_OK
    assert len(mail.outbox) == 1

    body = mail.outbox[0].body
    uid_match = re.search(r"uid=([^\s,&]+)", body)
    token_match = re.search(r"token=([^\s]+)", body)
    assert uid_match and token_match

    confirm_resp = client.post(
        reverse("auth-password-reset-confirm"),
        {
            "uid": uid_match.group(1),
            "token": token_match.group(1),
            "new_password": "NewStrongPass456!",
        },
        format="json",
    )
    assert confirm_resp.status_code == status.HTTP_200_OK

    login_new = client.post(
        reverse("auth-login"),
        {"email": "gamma@co.test", "password": "NewStrongPass456!"},
        format="json",
    )
    assert login_new.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_rbac_permissions_and_cross_organization_isolation() -> None:
    client_a = APIClient()
    org_a = _register_org(client_a, "Org Alpha", "admin_a@alpha.test")
    client_a.credentials(HTTP_AUTHORIZATION=f"Bearer {org_a['tokens']['access']}")

    client_b = APIClient()
    org_b = _register_org(client_b, "Org Beta", "admin_b@beta.test")
    client_b.credentials(HTTP_AUTHORIZATION=f"Bearer {org_b['tokens']['access']}")

    # Org A admin creates an Employee and a Business Analyst
    emp_resp = client_a.post(
        reverse("user-list"),
        {
            "email": "emp@alpha.test",
            "password": "EmployeePass123!",
            "first_name": "Sam",
            "last_name": "Employee",
            "roles": [RoleCode.EMPLOYEE],
        },
        format="json",
    )
    assert emp_resp.status_code == status.HTTP_201_CREATED
    emp_id = emp_resp.json()["data"]["id"]

    analyst_resp = client_a.post(
        reverse("user-list"),
        {
            "email": "analyst@alpha.test",
            "password": "AnalystPass123!",
            "first_name": "Ada",
            "last_name": "Analyst",
            "roles": [RoleCode.BUSINESS_ANALYST],
        },
        format="json",
    )
    assert analyst_resp.status_code == status.HTTP_201_CREATED

    # Company Admin cannot assign SUPER_ADMIN
    esc_resp = client_a.put(
        reverse("user-roles", kwargs={"pk": emp_id}),
        {"roles": [RoleCode.SUPER_ADMIN]},
        format="json",
    )
    assert esc_resp.status_code == status.HTTP_403_FORBIDDEN

    # Company Admin can promote Employee to Manager
    promote_resp = client_a.put(
        reverse("user-roles", kwargs={"pk": emp_id}),
        {"roles": [RoleCode.MANAGER]},
        format="json",
    )
    assert promote_resp.status_code == status.HTTP_200_OK
    assert promote_resp.json()["data"]["roles"] == [RoleCode.MANAGER]

    # Org B admin cannot list or access Org A users
    list_b = client_b.get(reverse("user-list"))
    assert list_b.status_code == status.HTTP_200_OK
    emails_b = [u["email"] for u in list_b.json()["data"]]
    assert "admin_b@beta.test" in emails_b
    assert "emp@alpha.test" not in emails_b

    cross_access = client_b.get(reverse("user-detail", kwargs={"pk": emp_id}))
    assert cross_access.status_code == status.HTTP_404_NOT_FOUND

    # Audit logs are strictly organization-isolated
    audit_b = client_b.get(reverse("audit-log-list"))
    assert audit_b.status_code == status.HTTP_200_OK
    org_a_id = org_a["user"]["organization"]
    assert all(entry["organization"] != org_a_id for entry in audit_b.json()["data"])
    assert AuditLog.objects.filter(organization_id=org_a_id, action="USER_ROLES_UPDATED").exists()
