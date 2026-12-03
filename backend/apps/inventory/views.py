"""API views for Inventory and Stock Movements."""
from django.db.models import F
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.catalog.models import Product
from apps.inventory.models import Inventory, StockMovement
from apps.inventory.selectors import get_inventory_valuation, get_low_stock_queryset
from apps.inventory.serializers import (
    InventorySerializer,
    InventoryValuationSerializer,
    StockAdjustmentSerializer,
    StockMovementSerializer,
)
from apps.inventory.services import record_stock_movement
from common.permissions import IsAnyOrgRoleReadOnlyOrManagerWrite
from common.responses import success_response


@extend_schema_view(
    list=extend_schema(summary="List inventory levels", tags=["Inventory"]),
    retrieve=extend_schema(summary="Retrieve product inventory", tags=["Inventory"]),
)
class InventoryViewSet(viewsets.ReadOnlyModelViewSet):
    """View inventory levels, alerts, valuation, and submit stock adjustments."""

    serializer_class = InventorySerializer
    permission_classes = [IsAuthenticated, IsAnyOrgRoleReadOnlyOrManagerWrite]
    search_fields = ["product__sku", "product__name"]
    ordering_fields = ["quantity_on_hand", "updated_at"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return Inventory.objects.none()
        qs = Inventory.objects.select_related("product", "product__category")
        if not (user.is_super_admin and not user.organization_id):
            qs = qs.for_organization(user.organization_id)
        if self.request.query_params.get("low_stock") == "true":
            qs = qs.filter(quantity_on_hand__lte=F("low_stock_threshold"))
        return qs

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        return success_response(data=InventorySerializer(self.get_object()).data)

    @extend_schema(responses={200: InventorySerializer(many=True)}, summary="List low-stock inventory alerts", tags=["Inventory"])
    @action(detail=False, methods=["get"], url_path="alerts")
    def alerts(self, request: Request) -> Response:
        qs = get_low_stock_queryset(request.user.organization_id)
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(InventorySerializer(page, many=True).data)
        return success_response(data=InventorySerializer(qs, many=True).data)

    @extend_schema(responses={200: InventoryValuationSerializer}, summary="Get total inventory valuation", tags=["Inventory"])
    @action(detail=False, methods=["get"], url_path="valuation")
    def valuation(self, request: Request) -> Response:
        summary = get_inventory_valuation(request.user.organization_id)
        return success_response(data=summary)

    @extend_schema(request=StockAdjustmentSerializer, responses={200: InventorySerializer}, summary="Adjust inventory stock", tags=["Inventory"])
    @action(detail=False, methods=["post"], url_path="adjust")
    def adjust(self, request: Request) -> Response:
        serializer = StockAdjustmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        product = get_object_or_404(
            Product.objects.for_organization(request.user.organization_id),
            id=serializer.validated_data["product_id"],
        )
        updated_inventory = record_stock_movement(
            organization=request.user.organization,
            product=product,
            movement_type=serializer.validated_data["movement_type"],
            quantity=serializer.validated_data["quantity"],
            actor=request.user,
            reference_type="MANUAL_ADJUSTMENT",
            reason=serializer.validated_data["reason"],
            request=request,
        )
        return success_response(data=InventorySerializer(updated_inventory).data)


@extend_schema_view(
    list=extend_schema(summary="List stock movement history", tags=["Inventory"]),
    retrieve=extend_schema(summary="Retrieve stock movement entry", tags=["Inventory"]),
)
class StockMovementViewSet(viewsets.ReadOnlyModelViewSet):
    """Organization-scoped immutable stock movement ledger."""

    serializer_class = StockMovementSerializer
    permission_classes = [IsAuthenticated, IsAnyOrgRoleReadOnlyOrManagerWrite]
    filterset_fields = ["product", "movement_type"]
    search_fields = ["product__sku", "product__name", "reason", "reference_id"]
    ordering_fields = ["created_at", "balance_after"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return StockMovement.objects.none()
        qs = StockMovement.objects.select_related("product", "performed_by")
        if user.is_super_admin and not user.organization_id:
            return qs
        return qs.for_organization(user.organization_id)

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        return success_response(data=StockMovementSerializer(self.get_object()).data)
