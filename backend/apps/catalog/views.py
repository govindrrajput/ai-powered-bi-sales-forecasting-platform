"""API views for Categories and Products."""
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.catalog.models import Category, Product
from apps.catalog.serializers import CategorySerializer, ProductSerializer, ProductUpdateSerializer
from apps.catalog.services import create_category, create_product, update_category, update_product
from common.permissions import IsAnyOrgRoleReadOnlyOrManagerWrite
from common.responses import success_response


@extend_schema_view(
    list=extend_schema(summary="List categories", tags=["Catalog"]),
    retrieve=extend_schema(summary="Retrieve category", tags=["Catalog"]),
    create=extend_schema(summary="Create category", tags=["Catalog"]),
    partial_update=extend_schema(summary="Update category", tags=["Catalog"]),
    destroy=extend_schema(summary="Delete category", tags=["Catalog"]),
)
class CategoryViewSet(viewsets.ModelViewSet):
    """CRUD API for organization-scoped product categories."""

    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated, IsAnyOrgRoleReadOnlyOrManagerWrite]
    filterset_fields = ["is_active", "parent"]
    search_fields = ["name", "slug", "description"]
    ordering_fields = ["name", "created_at"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return Category.objects.none()
        qs = Category.objects.select_related("parent")
        if user.is_super_admin and not user.organization_id:
            return qs
        return qs.for_organization(user.organization_id)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = create_category(
            organization=request.user.organization,
            data=serializer.validated_data,
            actor=request.user,
            request=request,
        )
        return success_response(data=CategorySerializer(category).data, status_code=status.HTTP_201_CREATED)

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        return success_response(data=CategorySerializer(self.get_object()).data)

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        serializer = CategorySerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_category(
            category=instance,
            data=serializer.validated_data,
            actor=request.user,
            request=request,
        )
        return success_response(data=CategorySerializer(updated).data)


@extend_schema_view(
    list=extend_schema(summary="List products", tags=["Catalog"]),
    retrieve=extend_schema(summary="Retrieve product", tags=["Catalog"]),
    create=extend_schema(summary="Create product", tags=["Catalog"]),
    partial_update=extend_schema(summary="Update product", tags=["Catalog"]),
    destroy=extend_schema(summary="Delete product", tags=["Catalog"]),
)
class ProductViewSet(viewsets.ModelViewSet):
    """CRUD API for organization-scoped products."""

    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticated, IsAnyOrgRoleReadOnlyOrManagerWrite]
    filterset_fields = ["status", "category"]
    search_fields = ["sku", "name", "description", "category__name"]
    ordering_fields = ["name", "sku", "selling_price", "cost_price", "created_at"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return Product.objects.none()
        qs = Product.objects.select_related("category", "inventory")
        if user.is_super_admin and not user.organization_id:
            return qs
        return qs.for_organization(user.organization_id)

    def get_serializer_class(self):
        if self.action == "partial_update":
            return ProductUpdateSerializer
        return ProductSerializer

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        initial_stock = data.pop("initial_stock", 0)
        product = create_product(
            organization=request.user.organization,
            data=data,
            initial_stock=initial_stock,
            actor=request.user,
            request=request,
        )
        return success_response(data=ProductSerializer(product).data, status_code=status.HTTP_201_CREATED)

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        return success_response(data=ProductSerializer(self.get_object()).data)

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        serializer = ProductUpdateSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_product(
            product=instance,
            data=serializer.validated_data,
            actor=request.user,
            request=request,
        )
        return success_response(data=ProductSerializer(updated).data)
