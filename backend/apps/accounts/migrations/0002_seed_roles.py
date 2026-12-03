"""Seed canonical RBAC roles."""
from django.db import migrations

ROLE_DEFINITIONS = [
    ("SUPER_ADMIN", "Super Admin", "Full platform-wide administration across organizations."),
    ("COMPANY_ADMIN", "Company Admin", "Full administrative control within a single organization."),
    ("MANAGER", "Manager", "Manage products, inventory, suppliers, customers, and orders."),
    ("EMPLOYEE", "Employee", "Operational access for orders, customers, and inventory lookup."),
    (
        "BUSINESS_ANALYST",
        "Business Analyst",
        "Read-only operations with full BI analytics, forecasting, and reports.",
    ),
]


def seed_roles(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    for code, name, description in ROLE_DEFINITIONS:
        Role.objects.get_or_create(
            code=code,
            defaults={"name": name, "description": description},
        )


def unseed_roles(apps, schema_editor):
    Role = apps.get_model("accounts", "Role")
    Role.objects.filter(code__in=[r[0] for r in ROLE_DEFINITIONS]).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_roles, reverse_code=unseed_roles),
    ]
