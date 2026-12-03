"""Business logic for organization creation and updates."""
from typing import Any

from django.db import transaction
from django.utils.text import slugify

from apps.audit.services import record_audit_log
from apps.organizations.models import Organization


def generate_unique_org_slug(name: str) -> str:
    """Create a unique URL-safe slug from an organization name."""
    base_slug = slugify(name)[:140] or "organization"
    slug = base_slug
    counter = 1
    while Organization.objects.filter(slug=slug).exists():
        slug = f"{base_slug}-{counter}"
        counter += 1
    return slug


@transaction.atomic
def create_organization(*, data: dict[str, Any], actor=None, request=None) -> Organization:
    """Create a new tenant organization and record an audit event."""
    payload = dict(data)
    if not payload.get("slug"):
        payload["slug"] = generate_unique_org_slug(payload["name"])

    org = Organization.objects.create(**payload)
    record_audit_log(
        action="ORGANIZATION_CREATED",
        resource_type="Organization",
        resource_id=str(org.id),
        organization=org,
        actor=actor,
        changes={"name": org.name, "slug": org.slug, "currency": org.currency},
        request=request,
    )
    return org


@transaction.atomic
def update_organization(
    *,
    organization: Organization,
    data: dict[str, Any],
    actor=None,
    request=None,
) -> Organization:
    """Update organization attributes and record changed fields."""
    changes = {}
    for field, new_val in data.items():
        old_val = getattr(organization, field)
        if old_val != new_val:
            changes[field] = {"old": str(old_val), "new": str(new_val)}
            setattr(organization, field, new_val)

    if changes:
        organization.save()
        record_audit_log(
            action="ORGANIZATION_UPDATED",
            resource_type="Organization",
            resource_id=str(organization.id),
            organization=organization,
            actor=actor,
            changes=changes,
            request=request,
        )
    return organization
