"""Service layer for category and product operations."""
from typing import Any

from django.db import transaction
from django.utils.text import slugify

from apps.audit.services import record_audit_log
from apps.catalog.models import Category, Product
from common.exceptions import BusinessLogicError, TenantIsolationError


def _generate_unique_category_slug(organization, name: str, exclude_id=None) -> str:
    base_slug = slugify(name)[:120] or "category"
    slug = base_slug
    counter = 1
    qs = Category.objects.for_organization(organization)
    if exclude_id:
        qs = qs.exclude(id=exclude_id)
    while qs.filter(slug=slug).exists():
        slug = f"{base_slug}-{counter}"
        counter += 1
    return slug


@transaction.atomic
def create_category(*, organization, data: dict[str, Any], actor=None, request=None) -> Category:
    """Create a category scoped to the organization."""
    payload = dict(data)
    parent = payload.get("parent")
    if parent is not None and parent.organization_id != organization.id:
        raise TenantIsolationError("Parent category must belong to the same organization.")

    if not payload.get("slug"):
        payload["slug"] = _generate_unique_category_slug(organization, payload["name"])

    category = Category.objects.create(organization=organization, **payload)
    record_audit_log(
        action="CATEGORY_CREATED",
        resource_type="Category",
        resource_id=str(category.id),
        organization=organization,
        actor=actor,
        changes={"name": category.name, "slug": category.slug},
        request=request,
    )
    return category


@transaction.atomic
def update_category(*, category: Category, data: dict[str, Any], actor=None, request=None) -> Category:
    """Update a category with parent validation."""
    payload = dict(data)
    parent = payload.get("parent")
    if parent is not None:
        if parent.id == category.id:
            raise BusinessLogicError("A category cannot be its own parent.")
        if parent.organization_id != category.organization_id:
            raise TenantIsolationError("Parent category must belong to the same organization.")

    for field, value in payload.items():
        setattr(category, field, value)
    category.save()

    record_audit_log(
        action="CATEGORY_UPDATED",
        resource_type="Category",
        resource_id=str(category.id),
        organization=category.organization,
        actor=actor,
        changes=payload,
        request=request,
    )
    return category


@transaction.atomic
def create_product(
    *,
    organization,
    data: dict[str, Any],
    initial_stock: int = 0,
    actor=None,
    request=None,
) -> Product:
    """Create a product and atomically initialize its inventory record."""
    from apps.inventory.models import Inventory, MovementType
    from apps.inventory.services import record_stock_movement

    payload = dict(data)
    category = payload["category"]
    if category.organization_id != organization.id:
        raise TenantIsolationError("Category must belong to the same organization.")

    payload["sku"] = payload["sku"].strip().upper()
    if Product.objects.for_organization(organization).filter(sku=payload["sku"]).exists():
        raise BusinessLogicError(f"A product with SKU '{payload['sku']}' already exists.")

    product = Product.objects.create(organization=organization, **payload)
    Inventory.objects.create(
        organization=organization,
        product=product,
        quantity_on_hand=0,
        reserved_quantity=0,
        low_stock_threshold=product.reorder_level,
    )

    if initial_stock > 0:
        record_stock_movement(
            organization=organization,
            product=product,
            movement_type=MovementType.IN,
            quantity=initial_stock,
            actor=actor,
            reference_type="INITIAL_STOCK",
            reference_id=str(product.id),
            reason="Initial stock on product creation",
            request=request,
        )

    record_audit_log(
        action="PRODUCT_CREATED",
        resource_type="Product",
        resource_id=str(product.id),
        organization=organization,
        actor=actor,
        changes={"sku": product.sku, "name": product.name, "initial_stock": initial_stock},
        request=request,
    )
    return Product.objects.select_related("category", "inventory").get(id=product.id)


@transaction.atomic
def update_product(*, product: Product, data: dict[str, Any], actor=None, request=None) -> Product:
    """Update product fields and synchronize inventory threshold if reorder_level changes."""
    from apps.inventory.models import Inventory

    payload = dict(data)
    if "category" in payload and payload["category"].organization_id != product.organization_id:
        raise TenantIsolationError("Category must belong to the same organization.")
    if "sku" in payload:
        payload["sku"] = payload["sku"].strip().upper()

    for field, value in payload.items():
        setattr(product, field, value)
    product.save()

    if "reorder_level" in payload:
        Inventory.objects.filter(product=product).update(low_stock_threshold=product.reorder_level)

    record_audit_log(
        action="PRODUCT_UPDATED",
        resource_type="Product",
        resource_id=str(product.id),
        organization=product.organization,
        actor=actor,
        changes={k: str(v) for k, v in payload.items()},
        request=request,
    )
    return product
