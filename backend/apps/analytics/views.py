"""API views for Executive Dashboard and Business Intelligence Analytics."""
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analytics.services import (
    get_category_performance,
    get_customer_buying_patterns,
    get_dashboard_summary,
    get_product_performance,
    get_revenue_margin_analytics,
    get_sales_analytics,
)
from common.permissions import IsAnalyticsViewer, IsAnyOrgRoleReadOnlyOrManagerWrite
from common.responses import success_response

DATE_PARAMS = [
    OpenApiParameter(name="start_date", type=str, required=False, description="YYYY-MM-DD"),
    OpenApiParameter(name="end_date", type=str, required=False, description="YYYY-MM-DD"),
]


class DashboardSummaryView(APIView):
    """Executive KPI summary endpoint for all authenticated organization users."""

    permission_classes = [IsAuthenticated, IsAnyOrgRoleReadOnlyOrManagerWrite]

    @extend_schema(parameters=DATE_PARAMS, responses={200: dict}, summary="Get executive dashboard summary", tags=["Analytics"])
    def get(self, request: Request) -> Response:
        data = get_dashboard_summary(
            organization_id=request.user.organization_id,
            start_date=request.query_params.get("start_date"),
            end_date=request.query_params.get("end_date"),
        )
        return success_response(data=data)


class SalesAnalyticsView(APIView):
    """Daily, weekly, monthly, and yearly sales trend & comparison endpoint."""

    permission_classes = [IsAuthenticated, IsAnalyticsViewer]

    @extend_schema(
        parameters=[
            *DATE_PARAMS,
            OpenApiParameter(name="granularity", type=str, required=False, enum=["daily", "weekly", "monthly", "yearly"]),
            OpenApiParameter(name="compare_start", type=str, required=False, description="YYYY-MM-DD"),
            OpenApiParameter(name="compare_end", type=str, required=False, description="YYYY-MM-DD"),
        ],
        responses={200: dict},
        summary="Get sales trends and period comparisons",
        tags=["Analytics"],
    )
    def get(self, request: Request) -> Response:
        data = get_sales_analytics(
            organization_id=request.user.organization_id,
            granularity=request.query_params.get("granularity", "daily"),
            start_date=request.query_params.get("start_date"),
            end_date=request.query_params.get("end_date"),
            compare_start=request.query_params.get("compare_start"),
            compare_end=request.query_params.get("compare_end"),
        )
        return success_response(data=data)


class RevenueMarginAnalyticsView(APIView):
    """Revenue, COGS, and profit margin analytics endpoint."""

    permission_classes = [IsAuthenticated, IsAnalyticsViewer]

    @extend_schema(
        parameters=[
            *DATE_PARAMS,
            OpenApiParameter(name="granularity", type=str, required=False, enum=["daily", "weekly", "monthly", "yearly"]),
        ],
        responses={200: dict},
        summary="Get revenue and profit margin breakdown",
        tags=["Analytics"],
    )
    def get(self, request: Request) -> Response:
        data = get_revenue_margin_analytics(
            organization_id=request.user.organization_id,
            granularity=request.query_params.get("granularity", "monthly"),
            start_date=request.query_params.get("start_date"),
            end_date=request.query_params.get("end_date"),
        )
        return success_response(data=data)


class CategoryPerformanceView(APIView):
    """Category-level revenue and profit performance."""

    permission_classes = [IsAuthenticated, IsAnalyticsViewer]

    @extend_schema(parameters=DATE_PARAMS, responses={200: dict}, summary="Get category performance", tags=["Analytics"])
    def get(self, request: Request) -> Response:
        data = get_category_performance(
            organization_id=request.user.organization_id,
            start_date=request.query_params.get("start_date"),
            end_date=request.query_params.get("end_date"),
        )
        return success_response(data=data)


class ProductPerformanceView(APIView):
    """Product-level revenue, units sold, and margin ranking."""

    permission_classes = [IsAuthenticated, IsAnalyticsViewer]

    @extend_schema(
        parameters=[*DATE_PARAMS, OpenApiParameter(name="limit", type=int, required=False)],
        responses={200: dict},
        summary="Get product performance",
        tags=["Analytics"],
    )
    def get(self, request: Request) -> Response:
        limit = min(int(request.query_params.get("limit", 20)), 100)
        data = get_product_performance(
            organization_id=request.user.organization_id,
            start_date=request.query_params.get("start_date"),
            end_date=request.query_params.get("end_date"),
            limit=limit,
        )
        return success_response(data=data)


class CustomerPatternAnalyticsView(APIView):
    """Customer buying pattern and retention analytics."""

    permission_classes = [IsAuthenticated, IsAnalyticsViewer]

    @extend_schema(parameters=DATE_PARAMS, responses={200: dict}, summary="Get customer buying patterns", tags=["Analytics"])
    def get(self, request: Request) -> Response:
        data = get_customer_buying_patterns(
            organization_id=request.user.organization_id,
            start_date=request.query_params.get("start_date"),
            end_date=request.query_params.get("end_date"),
        )
        return success_response(data=data)
