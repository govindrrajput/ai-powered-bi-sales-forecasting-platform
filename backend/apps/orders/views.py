"""API views for Orders, Payments, and PDF Invoices."""
from django.http import HttpResponse
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.orders.models import Order
from apps.orders.serializers import (
    OrderCreateSerializer,
    OrderDetailSerializer,
    OrderListSerializer,
    OrderStatusUpdateSerializer,
    PaymentCreateSerializer,
    PaymentSerializer,
)
from apps.orders.services import create_order, generate_invoice_pdf, record_payment, update_order_status
from common.permissions import IsOperationalWriteOrAnalystReadOnly
from common.responses import success_response


@extend_schema_view(
    list=extend_schema(summary="List sales orders", tags=["Orders"]),
    retrieve=extend_schema(summary="Retrieve order details", tags=["Orders"]),
    create=extend_schema(summary="Create sales order", tags=["Orders"]),
)
class OrderViewSet(viewsets.ModelViewSet):
    """Organization-isolated Order, Payment, and Invoice API."""

    serializer_class = OrderListSerializer
    permission_classes = [IsAuthenticated, IsOperationalWriteOrAnalystReadOnly]
    filterset_fields = ["status", "payment_status", "customer"]
    search_fields = ["order_number", "customer__name", "customer__email"]
    ordering_fields = ["ordered_at", "total_amount", "created_at"]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return Order.objects.none()
        qs = Order.objects.select_related("customer", "organization").prefetch_related("items__product", "payments")
        if not (user.is_super_admin and not user.organization_id):
            qs = qs.for_organization(user.organization_id)
        start_date = self.request.query_params.get("start_date")
        end_date = self.request.query_params.get("end_date")
        if start_date:
            qs = qs.filter(ordered_at__date__gte=start_date)
        if end_date:
            qs = qs.filter(ordered_at__date__lte=end_date)
        return qs

    def get_serializer_class(self):
        if self.action == "create":
            return OrderCreateSerializer
        if self.action == "retrieve":
            return OrderDetailSerializer
        if self.action == "update_status":
            return OrderStatusUpdateSerializer
        if self.action == "payments":
            return PaymentCreateSerializer
        return OrderListSerializer

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = create_order(
            organization=request.user.organization,
            customer_id=serializer.validated_data["customer_id"],
            items=serializer.validated_data["items"],
            discount_amount=serializer.validated_data["discount_amount"],
            tax_rate=serializer.validated_data["tax_rate"],
            initial_status=serializer.validated_data["status"],
            notes=serializer.validated_data["notes"],
            ordered_at=serializer.validated_data.get("ordered_at"),
            actor=request.user,
            request=request,
        )
        return success_response(
            data=OrderDetailSerializer(order).data,
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        return success_response(data=OrderDetailSerializer(self.get_object()).data)

    @extend_schema(request=OrderStatusUpdateSerializer, responses={200: OrderDetailSerializer}, summary="Update order status", tags=["Orders"])
    @action(detail=True, methods=["post"], url_path="status")
    def update_status(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        serializer = OrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = update_order_status(
            order=order,
            new_status=serializer.validated_data["status"],
            actor=request.user,
            request=request,
        )
        return success_response(data=OrderDetailSerializer(updated).data)

    @extend_schema(methods=["GET"], responses={200: PaymentSerializer(many=True)}, summary="List order payments", tags=["Orders"])
    @extend_schema(methods=["POST"], request=PaymentCreateSerializer, responses={201: PaymentSerializer}, summary="Record payment for order", tags=["Orders"])
    @action(detail=True, methods=["get", "post"], url_path="payments")
    def payments(self, request: Request, pk=None) -> Response:
        order = self.get_object()
        if request.method == "GET":
            return success_response(data=PaymentSerializer(order.payments.all(), many=True).data)

        serializer = PaymentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = record_payment(
            order=order,
            amount=serializer.validated_data["amount"],
            method=serializer.validated_data["method"],
            transaction_ref=serializer.validated_data["transaction_ref"],
            actor=request.user,
            request=request,
        )
        return success_response(data=PaymentSerializer(payment).data, status_code=status.HTTP_201_CREATED)

    @extend_schema(responses={(200, "application/pdf"): bytes}, summary="Download PDF invoice for order", tags=["Orders"])
    @action(detail=True, methods=["get"], url_path="invoice")
    def invoice(self, request: Request, pk=None) -> HttpResponse:
        order = self.get_object()
        pdf_bytes = generate_invoice_pdf(order)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="invoice-{order.order_number}.pdf"'
        return response
