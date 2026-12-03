"""Customer service operations."""
from decimal import Decimal
from typing import Any

from django.db import transaction

from apps.audit.services import record_audit_log
from apps.customers.models import Customer, CustomerSegment
from common.exceptions import BusinessLogicError


@transaction.atomic
def create_customer(*, organization, data: dict[str, Any], actor=None, request=None) -> Customer:
    """Create a customer inside the organization."""
    payload = dict(data)
    if payload.get("email"):
        payload["email"] = payload["email"].strip().lower()
        if Customer.objects.for_organization(organization).filter(email=payload["email"]).exists():
            raise BusinessLogicError("A customer with this email already exists in your organization.")

    customer = Customer.objects.create(organization=organization, **payload)
    record_audit_log(
        action="CUSTOMER_CREATED",
        resource_type="Customer",
        resource_id=str(customer.id),
        organization=organization,
        actor=actor,
        changes={"name": customer.name, "email": customer.email},
        request=request,
    )
    return customer


@transaction.atomic
def update_customer(*, customer: Customer, data: dict[str, Any], actor=None, request=None) -> Customer:
    """Update customer attributes."""
    payload = dict(data)
    if payload.get("email"):
        payload["email"] = payload["email"].strip().lower()
        if (
            Customer.objects.for_organization(customer.organization_id)
            .exclude(id=customer.id)
            .filter(email=payload["email"])
            .exists()
        ):
            raise BusinessLogicError("Another customer with this email already exists in your organization.")

    for field, value in payload.items():
        setattr(customer, field, value)
    customer.save()

    record_audit_log(
        action="CUSTOMER_UPDATED",
        resource_type="Customer",
        resource_id=str(customer.id),
        organization=customer.organization,
        actor=actor,
        changes={k: str(v) for k, v in payload.items()},
        request=request,
    )
    return customer


def refresh_customer_segment(customer: Customer) -> Customer:
    """Update customer segment dynamically based on order history and spending."""
    active_orders = customer.orders.exclude(status="CANCELLED")
    count = active_orders.count()
    total_spent = sum((o.total_amount for o in active_orders), Decimal("0.00"))

    if count >= 5 or total_spent >= Decimal("5000.00"):
        new_segment = CustomerSegment.VIP
    elif count >= 2:
        new_segment = CustomerSegment.REGULAR
    else:
        new_segment = CustomerSegment.NEW

    if customer.segment != new_segment and customer.segment != CustomerSegment.AT_RISK:
        customer.segment = new_segment
        customer.save(update_fields=["segment", "updated_at"])
    return customer
