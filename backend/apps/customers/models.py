"""Customer model with organization-level uniqueness and segmentation."""
from django.db import models
from django.db.models import Q

from common.models import OrganizationScopedModel


class CustomerSegment(models.TextChoices):
    """Customer lifecycle segmentation tiers."""

    NEW = "NEW", "New"
    REGULAR = "REGULAR", "Regular"
    VIP = "VIP", "VIP"
    AT_RISK = "AT_RISK", "At Risk"


class Customer(OrganizationScopedModel):
    """Business or individual customer scoped to an organization."""

    name = models.CharField(max_length=150)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    company_name = models.CharField(max_length=150, blank=True)
    address = models.TextField(blank=True)
    segment = models.CharField(
        max_length=20,
        choices=CustomerSegment.choices,
        default=CustomerSegment.NEW,
        db_index=True,
    )
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta(OrganizationScopedModel.Meta):
        db_table = "customers"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "email"],
                condition=~Q(email=""),
                name="uniq_customer_email_per_org",
            ),
        ]
        indexes = [
            models.Index(fields=["organization", "segment", "is_active"]),
        ]

    def __str__(self) -> str:
        return self.name
