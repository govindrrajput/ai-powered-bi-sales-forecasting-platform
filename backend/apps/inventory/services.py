"""Atomic service layer for inventory movements and adjustments."""
from django.db import transaction

from apps.audit.services import record_audit_log
from apps.inventory.models import Inventory, MovementType, StockMovement
from common.exceptions import BusinessLogicError, InsufficientStockError, TenantIsolationError


@transaction.atomic
def record_stock_movement(
    *,
    organization,
    product,
    movement_type: str,
    quantity: int,
    actor=None,
    reference_type: str = "",
    reference_id: str = "",
    reason: str = "",
    request=None,
) -> Inventory:
    """Atomically apply a stock IN, OUT, or ADJUSTMENT movement and log it."""
    if product.organization_id != organization.id:
        raise TenantIsolationError("Product does not belong to the active organization.")

    inventory = Inventory.objects.select_for_update().get(
        organization=organization,
        product=product,
    )

    if movement_type == MovementType.IN:
        if quantity <= 0:
            raise BusinessLogicError("Stock-in quantity must be greater than zero.")
        delta = quantity
    elif movement_type == MovementType.OUT:
        if quantity <= 0:
            raise BusinessLogicError("Stock-out quantity must be greater than zero.")
        if inventory.quantity_on_hand < quantity:
            raise InsufficientStockError(
                f"Insufficient stock for SKU '{product.sku}': "
                f"requested {quantity}, available {inventory.quantity_on_hand}."
            )
        delta = -quantity
    elif movement_type == MovementType.ADJUSTMENT:
        if quantity == 0:
            raise BusinessLogicError("Adjustment delta cannot be zero.")
        delta = quantity
        if inventory.quantity_on_hand + delta < 0:
            raise InsufficientStockError(
                f"Adjustment would result in negative inventory for SKU '{product.sku}'."
            )
    else:
        raise BusinessLogicError(f"Unsupported movement type '{movement_type}'.")

    new_balance = inventory.quantity_on_hand + delta
    inventory.quantity_on_hand = new_balance
    inventory.save(update_fields=["quantity_on_hand", "updated_at"])

    StockMovement.objects.create(
        organization=organization,
        product=product,
        performed_by=actor if getattr(actor, "is_authenticated", False) else None,
        movement_type=movement_type,
        quantity_delta=delta,
        balance_after=new_balance,
        reference_type=reference_type,
        reference_id=str(reference_id),
        reason=reason,
    )

    if reference_type in {"", "MANUAL_ADJUSTMENT"}:
        record_audit_log(
            action="STOCK_ADJUSTED",
            resource_type="Inventory",
            resource_id=str(inventory.id),
            organization=organization,
            actor=actor,
            changes={
                "sku": product.sku,
                "movement_type": movement_type,
                "quantity_delta": delta,
                "balance_after": new_balance,
                "reason": reason,
            },
            request=request,
        )

    if delta < 0 and new_balance <= inventory.low_stock_threshold:
        from apps.notifications.tasks import dispatch_low_stock_alert_task

        org_id = str(organization.id)
        prod_id = str(product.id)
        sku = product.sku
        prod_name = product.name
        threshold = inventory.low_stock_threshold
        transaction.on_commit(
            lambda: dispatch_low_stock_alert_task.delay(
                org_id, prod_id, sku, prod_name, new_balance, threshold
            )
        )

    return inventory
