"""API views for AI/ML sales forecasting."""
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.forecasting.models import Forecast, ForecastRun, ForecastRunStatus, MLModel
from apps.forecasting.serializers import (
    ForecastRunDetailSerializer,
    ForecastRunListSerializer,
    ForecastRunTriggerSerializer,
    ForecastSerializer,
    MLModelSerializer,
)
from apps.forecasting.services import trigger_forecast_run
from common.permissions import IsAnalyticsViewer
from common.responses import success_response


@extend_schema_view(
    list=extend_schema(summary="List forecast runs", tags=["Forecasting"]),
    retrieve=extend_schema(summary="Retrieve forecast run details", tags=["Forecasting"]),
    create=extend_schema(
        request=ForecastRunTriggerSerializer,
        responses={201: ForecastRunDetailSerializer},
        summary="Trigger ML forecasting pipeline",
        tags=["Forecasting"],
    ),
)
class ForecastRunViewSet(viewsets.ModelViewSet):
    """Trigger and inspect ML sales forecasting runs."""

    serializer_class = ForecastRunListSerializer
    permission_classes = [IsAuthenticated, IsAnalyticsViewer]
    filterset_fields = ["status", "granularity", "horizon_days", "product"]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return ForecastRun.objects.none()
        qs = ForecastRun.objects.select_related("selected_model", "product").prefetch_related("forecasts")
        if user.is_super_admin and not user.organization_id:
            return qs
        return qs.for_organization(user.organization_id)

    def get_serializer_class(self):
        if self.action == "create":
            return ForecastRunTriggerSerializer
        if self.action == "retrieve":
            return ForecastRunDetailSerializer
        return ForecastRunListSerializer

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = ForecastRunTriggerSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        run = trigger_forecast_run(
            organization=request.user.organization,
            actor=request.user,
            horizon_days=serializer.validated_data["horizon_days"],
            granularity=serializer.validated_data["granularity"],
            product_id=serializer.validated_data.get("product_id"),
            request=request,
        )
        return success_response(
            data=ForecastRunDetailSerializer(run).data,
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        return success_response(data=ForecastRunDetailSerializer(self.get_object()).data)


@extend_schema_view(
    list=extend_schema(summary="List forecast prediction points", tags=["Forecasting"]),
)
class ForecastViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only forecast horizon predictions."""

    serializer_class = ForecastSerializer
    permission_classes = [IsAuthenticated, IsAnalyticsViewer]
    filterset_fields = ["forecast_run", "product"]
    ordering_fields = ["forecast_date", "predicted_value"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return Forecast.objects.none()
        qs = Forecast.objects.select_related("product", "forecast_run")
        if user.is_super_admin and not user.organization_id:
            return qs
        return qs.for_organization(user.organization_id)


@extend_schema_view(
    list=extend_schema(summary="List trained ML model metadata", tags=["Forecasting"]),
)
class MLModelViewSet(viewsets.ReadOnlyModelViewSet):
    """Read-only registry of trained ML models."""

    serializer_class = MLModelSerializer
    permission_classes = [IsAuthenticated, IsAnalyticsViewer]
    filterset_fields = ["algorithm", "is_active"]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return MLModel.objects.none()
        qs = MLModel.objects.all()
        if user.is_super_admin and not user.organization_id:
            return qs
        return qs.for_organization(user.organization_id)


class ActualVsPredictedView(APIView):
    """Return actual vs predicted backtest series and future forecasts for the latest completed run."""

    permission_classes = [IsAuthenticated, IsAnalyticsViewer]

    @extend_schema(
        parameters=[
            OpenApiParameter(name="product_id", type=str, required=False),
            OpenApiParameter(name="run_id", type=str, required=False),
        ],
        responses={200: dict},
        summary="Get actual vs predicted comparison",
        tags=["Forecasting"],
    )
    def get(self, request: Request) -> Response:
        qs = ForecastRun.objects.for_organization(request.user.organization_id).filter(
            status=ForecastRunStatus.COMPLETED
        )
        run_id = request.query_params.get("run_id")
        product_id = request.query_params.get("product_id")
        if run_id:
            qs = qs.filter(id=run_id)
        elif product_id:
            qs = qs.filter(product_id=product_id)
        else:
            qs = qs.filter(product__isnull=True)

        run = qs.select_related("selected_model", "product").prefetch_related("forecasts").order_by("-completed_at").first()
        if not run:
            return success_response(
                data={
                    "run_id": None,
                    "backtest": [],
                    "forecasts": [],
                    "message": "No completed forecast run found for this scope.",
                }
            )

        return success_response(
            data={
                "run_id": str(run.id),
                "selected_algorithm": run.selected_model.algorithm if run.selected_model else None,
                "metrics": {"mae": run.mae, "rmse": run.rmse, "mape": run.mape},
                "backtest": run.backtest_results,
                "forecasts": ForecastSerializer(run.forecasts.all(), many=True).data,
            }
        )
