"""Common abstract base models and organization-scoped query helpers."""
import uuid

from django.db import models


class BaseModel(models.Model):
    """Abstract base model providing UUID primary key and audit timestamps."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]


class OrganizationScopedQuerySet(models.QuerySet):
    """QuerySet helper enforcing organization-level filtering."""

    def for_organization(self, organization) -> "OrganizationScopedQuerySet":
        if organization is None:
            return self.none()
        org_id = getattr(organization, "id", organization)
        return self.filter(organization_id=org_id)


class OrganizationScopedManager(models.Manager):
    """Default manager exposing organization-scoped filtering."""

    def get_queryset(self) -> OrganizationScopedQuerySet:
        return OrganizationScopedQuerySet(self.model, using=self._db)

    def for_organization(self, organization) -> OrganizationScopedQuerySet:
        return self.get_queryset().for_organization(organization)


class OrganizationScopedModel(BaseModel):
    """Abstract base model for all multi-tenant business entities."""

    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        related_name="%(app_label)s_%(class)s_set",
        db_index=True,
    )

    objects = OrganizationScopedManager()

    class Meta(BaseModel.Meta):
        abstract = True
