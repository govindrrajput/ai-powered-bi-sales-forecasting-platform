"""API views for Customer CRM."""
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.customers.models import Customer
from apps.customers.selectors import get_customer_segment_summary, get_customers_with_metrics
from apps.customers.serializers import CustomerSegmentSummarySerializer, CustomerSerializer
from apps.customers.services import create_customer, update_customer
from apps.orders.serializers import OrderListSerializer
from common.permissions import IsOperationalWriteOrAnalystReadOnly
from common.responses import success_response


@extend_schema_view(
    list=extend_schema(summary="List customers with spend metrics", tags=["Customers"]),
    retrieve=extend_schema(summary="Retrieve customer details", tags=["Customers"]),
    create=extend_schema(summary="Create customer", tags=["Customers"]),
    partial_update=extend_schema(summary="Update customer", tags=["Customers"]),
    destroy=extend_schema(summary="Delete customer", tags=["Customers"]),
)
class CustomerViewSet(viewsets.ModelViewSet):
    """CRUD and purchase analytics API for customers."""

    serializer_class = CustomerSerializer
    permission_classes = [IsAuthenticated, IsOperationalWriteOrAnalystReadOnly]
    filterset_fields = ["segment", "is_active"]
    search_fields = ["name", "email", "phone", "company_name"]
    ordering_fields = ["name", "created_at", "total_spent", "total_orders"]
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return Customer.objects.none()
        return get_customers_with_metrics(user.organization_id)

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        customer = create_customer(
            organization=request.user.organization,
            data=serializer.validated_data,
            actor=request.user,
            request=request,
        )
        customer_with_metrics = get_customers_with_metrics(request.user.organization_id).get(id=customer.id)
        return success_response(
            data=CustomerSerializer(customer_with_metrics).data,
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        return success_response(data=CustomerSerializer(self.get_object()).data)

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        serializer = CustomerSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        updated = update_customer(
            customer=instance,
            data=serializer.validated_data,
            actor=request.user,
            request=request,
        )
        refreshed = get_customers_with_metrics(request.user.organization_id).get(id=updated.id)
        return success_response(data=CustomerSerializer(refreshed).data)

    @extend_schema(responses={200: OrderListSerializer(many=True)}, summary="Get customer purchase history", tags=["Customers"])
    @action(detail=True, methods=["get"], url_path="orders")
    def orders(self, request: Request, pk=None) -> Response:
        customer = self.get_object()
        qs = customer.orders.prefetch_related("items").order_by("-ordered_at")
        page = self.paginate_queryset(qs)
        if page is not None:
            return self.get_paginated_response(OrderListSerializer(page, many=True).data)
        return success_response(data=OrderListSerializer(qs, many=True).data)

    @extend_schema(responses={200: CustomerSegmentSummarySerializer(many=True)}, summary="Get customer segment breakdown", tags=["Customers"])
    @action(detail=False, methods=["get"], url_path="segments")
    def segments(self, request: Request) -> Response:
        data = get_customer_segment_summary(request.user.organization_id)
        return success_response(data=data)
