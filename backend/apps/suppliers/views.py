"""API views for suppliers, product links, and purchase records."""
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.suppliers.models import PurchaseRecord, Supplier
from apps.suppliers.serializers import PurchaseRecordSerializer, SupplierProductSerializer, SupplierSerializer
from apps.suppliers.services import create_purchase_record, create_supplier, link_supplier_product
from common.permissions import IsAnyOrgRoleReadOnlyOrManagerWrite
from common.responses import success_response


@extend_schema_view(
    list=extend_schema(summary="List suppliers", tags=["Suppliers"]),
    retrieve=extend_schema(summary="Retrieve supplier", tags=["Suppliers"]),
    create=extend_schema(summary="Create supplier", tags=["Suppliers"]),
    partial_update=extend_schema(summary="Update supplier", tags=["Suppliers"]),
    destroy=extend_schema(summary="Delete supplier", tags=["Suppliers"]),
)
class SupplierViewSet(viewsets.ModelViewSet):
    """CRUD API for suppliers and supplier-product relationships."""

    serializer_class = SupplierSerializer
    permission_classes = [IsAuthenticated, IsAnyOrgRoleReadOnlyOrManagerWrite]
    filterset_fields = ["is_active"]
    search_fields = ["name", "contact_person", "email", "phone"]
    ordering_fields = ["name", "lead_time_days", "created_at"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return Supplier.objects.none()
        qs = Supplier.objects.all()
        if user.is_super_admin and not user.organization_id:
            return qs
        return qs.for_organization(user.organization_id)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        supplier = create_supplier(
            organization=request.user.organization,
            data=serializer.validated_data,
            actor=request.user,
            request=request,
        )
        return success_response(data=SupplierSerializer(supplier).data, status_code=status.HTTP_201_CREATED)

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        return success_response(data=SupplierSerializer(self.get_object()).data)

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        serializer = SupplierSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(data=SupplierSerializer(instance).data)

    @extend_schema(
        methods=["GET"],
        responses={200: SupplierProductSerializer(many=True)},
        summary="List products supplied by this supplier",
        tags=["Suppliers"],
    )
    @extend_schema(
        methods=["POST"],
        request=SupplierProductSerializer,
        responses={201: SupplierProductSerializer},
        summary="Link product to supplier",
        tags=["Suppliers"],
    )
    @action(detail=True, methods=["get", "post"], url_path="products")
    def products(self, request: Request, pk=None) -> Response:
        supplier = self.get_object()
        if request.method == "GET":
            links = supplier.supplier_products.select_related("product").all()
            return success_response(data=SupplierProductSerializer(links, many=True).data)

        serializer = SupplierProductSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        link = link_supplier_product(
            organization=request.user.organization,
            supplier=supplier,
            product=serializer.validated_data["product"],
            unit_cost=serializer.validated_data["unit_cost"],
            supplier_sku=serializer.validated_data.get("supplier_sku", ""),
            is_preferred=serializer.validated_data.get("is_preferred", False),
        )
        return success_response(data=SupplierProductSerializer(link).data, status_code=status.HTTP_201_CREATED)


@extend_schema_view(
    list=extend_schema(summary="List purchase records", tags=["Suppliers"]),
    retrieve=extend_schema(summary="Retrieve purchase record", tags=["Suppliers"]),
    create=extend_schema(summary="Record supplier purchase (auto stock-in)", tags=["Suppliers"]),
)
class PurchaseRecordViewSet(viewsets.ModelViewSet):
    """Manage supplier purchase records."""

    serializer_class = PurchaseRecordSerializer
    permission_classes = [IsAuthenticated, IsAnyOrgRoleReadOnlyOrManagerWrite]
    filterset_fields = ["supplier", "product"]
    search_fields = ["reference_no", "supplier__name", "product__sku", "product__name"]
    ordering_fields = ["purchased_at", "total_cost"]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return PurchaseRecord.objects.none()
        qs = PurchaseRecord.objects.select_related("supplier", "product")
        if user.is_super_admin and not user.organization_id:
            return qs
        return qs.for_organization(user.organization_id)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        purchase = create_purchase_record(
            organization=request.user.organization,
            supplier=serializer.validated_data["supplier"],
            product=serializer.validated_data["product"],
            quantity=serializer.validated_data["quantity"],
            unit_cost=serializer.validated_data["unit_cost"],
            reference_no=serializer.validated_data.get("reference_no", ""),
            purchased_at=serializer.validated_data.get("purchased_at"),
            actor=request.user,
            request=request,
        )
        return success_response(
            data=PurchaseRecordSerializer(purchase).data,
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        return success_response(data=PurchaseRecordSerializer(self.get_object()).data)
