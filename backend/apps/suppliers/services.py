"""Service layer for supplier relationships and stock-in purchase records."""
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from django.db import transaction

from apps.audit.services import record_audit_log
from apps.inventory.models import MovementType
from apps.inventory.services import record_stock_movement
from apps.suppliers.models import PurchaseRecord, Supplier, SupplierProduct
from common.exceptions import BusinessLogicError, TenantIsolationError


@transaction.atomic
def create_supplier(*, organization, data: dict[str, Any], actor=None, request=None) -> Supplier:
    """Create a supplier scoped to the organization."""
    payload = dict(data)
    if payload.get("email"):
        payload["email"] = payload["email"].strip().lower()
        if Supplier.objects.for_organization(organization).filter(email=payload["email"]).exists():
            raise BusinessLogicError("A supplier with this email already exists in your organization.")

    supplier = Supplier.objects.create(organization=organization, **payload)
    record_audit_log(
        action="SUPPLIER_CREATED",
        resource_type="Supplier",
        resource_id=str(supplier.id),
        organization=organization,
        actor=actor,
        changes={"name": supplier.name},
        request=request,
    )
    return supplier


@transaction.atomic
def link_supplier_product(
    *,
    organization,
    supplier: Supplier,
    product,
    unit_cost: Decimal,
    supplier_sku: str = "",
    is_preferred: bool = False,
) -> SupplierProduct:
    """Create or update a supplier-product relationship."""
    if supplier.organization_id != organization.id or product.organization_id != organization.id:
        raise TenantIsolationError("Supplier and product must belong to your organization.")

    link, _ = SupplierProduct.objects.update_or_create(
        supplier=supplier,
        product=product,
        defaults={
            "organization": organization,
            "unit_cost": unit_cost,
            "supplier_sku": supplier_sku,
            "is_preferred": is_preferred,
        },
    )
    return link


@transaction.atomic
def create_purchase_record(
    *,
    organization,
    supplier: Supplier,
    product,
    quantity: int,
    unit_cost: Decimal,
    reference_no: str = "",
    purchased_at=None,
    actor=None,
    request=None,
) -> PurchaseRecord:
    """Record a supplier purchase and atomically add purchased stock to inventory."""
    if supplier.organization_id != organization.id or product.organization_id != organization.id:
        raise TenantIsolationError("Supplier and product must belong to your organization.")
    if quantity <= 0:
        raise BusinessLogicError("Purchase quantity must be greater than zero.")

    total_cost = (Decimal(quantity) * unit_cost).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    kwargs: dict[str, Any] = {
        "organization": organization,
        "supplier": supplier,
        "product": product,
        "recorded_by": actor if getattr(actor, "is_authenticated", False) else None,
        "quantity": quantity,
        "unit_cost": unit_cost,
        "total_cost": total_cost,
        "reference_no": reference_no,
    }
    if purchased_at is not None:
        kwargs["purchased_at"] = purchased_at

    purchase = PurchaseRecord.objects.create(**kwargs)

    record_stock_movement(
        organization=organization,
        product=product,
        movement_type=MovementType.IN,
        quantity=quantity,
        actor=actor,
        reference_type="PURCHASE_RECORD",
        reference_id=str(purchase.id),
        reason=f"Purchase from {supplier.name}",
        request=request,
    )

    record_audit_log(
        action="PURCHASE_RECORDED",
        resource_type="PurchaseRecord",
        resource_id=str(purchase.id),
        organization=organization,
        actor=actor,
        changes={
            "supplier": supplier.name,
            "product_sku": product.sku,
            "quantity": quantity,
            "total_cost": str(total_cost),
        },
        request=request,
    )
    return purchase
