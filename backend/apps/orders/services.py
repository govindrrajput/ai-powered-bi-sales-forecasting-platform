"""Business logic for order creation, status transitions, payments, and PDF invoices."""
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO
from typing import Any
import uuid

from django.db import transaction
from django.db.models import Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.audit.services import record_audit_log
from apps.catalog.models import Product, ProductStatus
from apps.customers.models import Customer
from apps.customers.services import refresh_customer_segment
from apps.inventory.models import MovementType
from apps.inventory.services import record_stock_movement
from apps.orders.models import (
    Order,
    OrderItem,
    OrderStatus,
    Payment,
    PaymentRecordStatus,
    PaymentStatus,
)
from common.exceptions import BusinessLogicError, TenantIsolationError

STOCK_DEDUCTED_STATUSES = {
    OrderStatus.CONFIRMED,
    OrderStatus.PROCESSING,
    OrderStatus.SHIPPED,
    OrderStatus.DELIVERED,
}


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _generate_order_number(organization) -> str:
    date_part = timezone.now().strftime("%Y%m%d")
    suffix = uuid.uuid4().hex[:6].upper()
    candidate = f"ORD-{date_part}-{suffix}"
    while Order.objects.for_organization(organization).filter(order_number=candidate).exists():
        suffix = uuid.uuid4().hex[:6].upper()
        candidate = f"ORD-{date_part}-{suffix}"
    return candidate


@transaction.atomic
def create_order(
    *,
    organization,
    customer_id,
    items: list[dict[str, Any]],
    discount_amount: Decimal = Decimal("0.00"),
    tax_rate: Decimal = Decimal("0.00"),
    initial_status: str = OrderStatus.CONFIRMED,
    notes: str = "",
    ordered_at=None,
    actor=None,
    request=None,
) -> Order:
    """Create a multi-item order, compute totals server-side, and deduct stock if confirmed."""
    if not items:
        raise BusinessLogicError("Order must contain at least one item.")
    if initial_status == OrderStatus.CANCELLED:
        raise BusinessLogicError("Cannot create an order directly in CANCELLED status.")

    try:
        customer = Customer.objects.get(id=customer_id)
    except Customer.DoesNotExist as exc:
        raise BusinessLogicError("Customer does not exist.") from exc
    if customer.organization_id != organization.id:
        raise TenantIsolationError("Customer does not belong to your organization.")

    seen_products: set[str] = set()
    prepared_items: list[dict[str, Any]] = []
    subtotal = Decimal("0.00")

    for item in items:
        pid = str(item["product_id"])
        if pid in seen_products:
            raise BusinessLogicError("Duplicate product entries in order items are not allowed.")
        seen_products.add(pid)

        try:
            product = Product.objects.get(id=item["product_id"])
        except Product.DoesNotExist as exc:
            raise BusinessLogicError(f"Product '{pid}' not found.") from exc
        if product.organization_id != organization.id:
            raise TenantIsolationError("All products must belong to your organization.")
        if product.status != ProductStatus.ACTIVE:
            raise BusinessLogicError(f"Product '{product.sku}' is not active for sale.")

        qty = int(item["quantity"])
        if qty <= 0:
            raise BusinessLogicError("Item quantity must be greater than zero.")

        item_discount = _money(Decimal(item.get("discount_amount", Decimal("0.00"))))
        gross_line = _money(product.selling_price * qty)
        if item_discount < Decimal("0.00") or item_discount > gross_line:
            raise BusinessLogicError(f"Invalid discount amount for SKU '{product.sku}'.")

        line_total = _money(gross_line - item_discount)
        subtotal += line_total

        prepared_items.append(
            {
                "product": product,
                "quantity": qty,
                "unit_price": product.selling_price,
                "unit_cost": product.cost_price,
                "discount_amount": item_discount,
                "line_total": line_total,
            }
        )

    order_discount = _money(discount_amount)
    if order_discount < Decimal("0.00") or order_discount > subtotal:
        raise BusinessLogicError("Order discount cannot be negative or exceed subtotal.")

    taxable_amount = _money(subtotal - order_discount)
    tax_amount = _money(taxable_amount * (tax_rate / Decimal("100")))
    total_amount = _money(taxable_amount + tax_amount)

    order_kwargs: dict[str, Any] = {
        "organization": organization,
        "customer": customer,
        "created_by": actor if getattr(actor, "is_authenticated", False) else None,
        "order_number": _generate_order_number(organization),
        "status": initial_status,
        "payment_status": PaymentStatus.UNPAID,
        "subtotal": subtotal,
        "discount_amount": order_discount,
        "tax_rate": tax_rate,
        "tax_amount": tax_amount,
        "total_amount": total_amount,
        "notes": notes,
    }
    if ordered_at is not None:
        order_kwargs["ordered_at"] = ordered_at

    order = Order.objects.create(**order_kwargs)

    for entry in prepared_items:
        OrderItem.objects.create(order=order, **entry)
        if initial_status in STOCK_DEDUCTED_STATUSES:
            record_stock_movement(
                organization=organization,
                product=entry["product"],
                movement_type=MovementType.OUT,
                quantity=entry["quantity"],
                actor=actor,
                reference_type="ORDER",
                reference_id=str(order.id),
                reason=f"Order {order.order_number}",
                request=request,
            )

    refresh_customer_segment(customer)

    record_audit_log(
        action="ORDER_CREATED",
        resource_type="Order",
        resource_id=str(order.id),
        organization=organization,
        actor=actor,
        changes={
            "order_number": order.order_number,
            "status": order.status,
            "total_amount": str(order.total_amount),
            "item_count": len(prepared_items),
        },
        request=request,
    )

    from apps.notifications.tasks import dispatch_order_notification_task

    order_id = str(order.id)
    order_num = order.order_number
    order_status = order.status
    order_total = order.total_amount
    transaction.on_commit(
        lambda: dispatch_order_notification_task.delay(
            order_id,
            f"New Order {order_num}",
            f"Order {order_num} was created in status {order_status} (Total: {order_total:.2f}).",
        )
    )
    return order


@transaction.atomic
def update_order_status(*, order: Order, new_status: str, actor=None, request=None) -> Order:
    """Transition order status and synchronize inventory deductions/restorations."""
    old_status = order.status
    if old_status == new_status:
        return order

    if old_status == OrderStatus.CANCELLED:
        raise BusinessLogicError("Cannot change the status of a cancelled order.")
    if old_status == OrderStatus.DELIVERED and new_status == OrderStatus.CANCELLED:
        raise BusinessLogicError("Delivered orders cannot be cancelled.")

    items = list(order.items.select_related("product"))

    if old_status not in STOCK_DEDUCTED_STATUSES and new_status in STOCK_DEDUCTED_STATUSES:
        for item in items:
            record_stock_movement(
                organization=order.organization,
                product=item.product,
                movement_type=MovementType.OUT,
                quantity=item.quantity,
                actor=actor,
                reference_type="ORDER",
                reference_id=str(order.id),
                reason=f"Order {order.order_number} confirmed",
                request=request,
            )
    elif old_status in STOCK_DEDUCTED_STATUSES and new_status == OrderStatus.CANCELLED:
        for item in items:
            record_stock_movement(
                organization=order.organization,
                product=item.product,
                movement_type=MovementType.IN,
                quantity=item.quantity,
                actor=actor,
                reference_type="ORDER_CANCELLED",
                reference_id=str(order.id),
                reason=f"Order {order.order_number} cancelled",
                request=request,
            )

    order.status = new_status
    order.save(update_fields=["status", "updated_at"])
    refresh_customer_segment(order.customer)

    record_audit_log(
        action="ORDER_STATUS_UPDATED",
        resource_type="Order",
        resource_id=str(order.id),
        organization=order.organization,
        actor=actor,
        changes={"old_status": old_status, "new_status": new_status},
        request=request,
    )

    from apps.notifications.tasks import dispatch_order_notification_task

    order_id = str(order.id)
    order_num = order.order_number
    transaction.on_commit(
        lambda: dispatch_order_notification_task.delay(
            order_id,
            f"Order {order_num} Updated",
            f"Order {order_num} status changed from {old_status} to {new_status}.",
        )
    )
    return order


@transaction.atomic
def record_payment(
    *,
    order: Order,
    amount: Decimal,
    method: str,
    transaction_ref: str = "",
    actor=None,
    request=None,
) -> Payment:
    """Record a payment against an order and recalculate payment_status."""
    if order.status == OrderStatus.CANCELLED:
        raise BusinessLogicError("Cannot record payment for a cancelled order.")

    amount = _money(amount)
    if amount <= Decimal("0.00"):
        raise BusinessLogicError("Payment amount must be greater than zero.")

    already_paid = order.payments.filter(status=PaymentRecordStatus.COMPLETED).aggregate(
        total=Coalesce(Sum("amount"), Decimal("0.00"))
    )["total"]

    if already_paid + amount > order.total_amount:
        remaining = _money(order.total_amount - already_paid)
        raise BusinessLogicError(f"Payment exceeds remaining order balance of {remaining}.")

    payment = Payment.objects.create(
        organization=order.organization,
        order=order,
        recorded_by=actor if getattr(actor, "is_authenticated", False) else None,
        amount=amount,
        method=method,
        status=PaymentRecordStatus.COMPLETED,
        transaction_ref=transaction_ref,
    )

    new_paid_total = already_paid + amount
    if new_paid_total >= order.total_amount:
        order.payment_status = PaymentStatus.PAID
    elif new_paid_total > Decimal("0.00"):
        order.payment_status = PaymentStatus.PARTIAL
    order.save(update_fields=["payment_status", "updated_at"])

    record_audit_log(
        action="PAYMENT_RECORDED",
        resource_type="Payment",
        resource_id=str(payment.id),
        organization=order.organization,
        actor=actor,
        changes={
            "order_number": order.order_number,
            "amount": str(amount),
            "method": method,
            "payment_status": order.payment_status,
        },
        request=request,
    )
    return payment


def generate_invoice_pdf(order: Order) -> bytes:
    """Render a professional PDF invoice for an order using ReportLab."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=LETTER, title=f"Invoice {order.order_number}")
    styles = getSampleStyleSheet()
    elements = []

    org = order.organization
    currency = org.currency or "USD"

    elements.append(Paragraph(f"<b>{org.name}</b>", styles["Title"]))
    elements.append(Paragraph(f"Invoice #: <b>{order.order_number}</b>", styles["Heading2"]))
    elements.append(
        Paragraph(
            f"Date: {order.ordered_at.strftime('%Y-%m-%d %H:%M UTC')} | "
            f"Status: {order.status} | Payment: {order.payment_status}",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 12))

    elements.append(Paragraph("<b>Bill To:</b>", styles["Heading3"]))
    elements.append(Paragraph(order.customer.name, styles["Normal"]))
    if order.customer.company_name:
        elements.append(Paragraph(order.customer.company_name, styles["Normal"]))
    if order.customer.email:
        elements.append(Paragraph(order.customer.email, styles["Normal"]))
    elements.append(Spacer(1, 16))

    table_data = [["SKU", "Product", "Qty", f"Unit Price ({currency})", f"Discount ({currency})", f"Line Total ({currency})"]]
    for item in order.items.select_related("product").all():
        table_data.append(
            [
                item.product.sku,
                item.product.name,
                str(item.quantity),
                f"{item.unit_price:.2f}",
                f"{item.discount_amount:.2f}",
                f"{item.line_total:.2f}",
            ]
        )

    table_data.extend(
        [
            ["", "", "", "", "Subtotal:", f"{order.subtotal:.2f}"],
            ["", "", "", "", "Order Discount:", f"-{order.discount_amount:.2f}"],
            ["", "", "", "", f"Tax ({order.tax_rate:.2f}%):", f"{order.tax_amount:.2f}"],
            ["", "", "", "", f"Total ({currency}):", f"{order.total_amount:.2f}"],
        ]
    )

    table = Table(table_data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -5), 0.5, colors.HexColor("#CBD5E1")),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("FONTNAME", (4, -1), (-1, -1), "Helvetica-Bold"),
                ("LINEABOVE", (4, -4), (-1, -4), 1, colors.HexColor("#64748B")),
                ("LINEABOVE", (4, -1), (-1, -1), 1.5, colors.HexColor("#0F172A")),
            ]
        )
    )
    elements.append(table)

    doc.build(elements)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
