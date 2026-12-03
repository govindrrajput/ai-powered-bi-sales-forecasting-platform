"""API views for exporting CSV, Excel, and PDF reports."""
from django.http import HttpResponse
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.views import APIView

from apps.reports.services import export_report
from common.permissions import IsAnalyticsViewer


class ReportExportView(APIView):
    """Export business reports in CSV, Excel (XLSX), or PDF format."""

    permission_classes = [IsAuthenticated, IsAnalyticsViewer]

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="report_type",
                type=str,
                required=True,
                enum=["sales", "revenue", "inventory", "customers", "forecasting"],
            ),
            OpenApiParameter(
                name="export_format",
                type=str,
                required=False,
                enum=["csv", "xlsx", "pdf"],
            ),
            OpenApiParameter(name="start_date", type=str, required=False, description="YYYY-MM-DD"),
            OpenApiParameter(name="end_date", type=str, required=False, description="YYYY-MM-DD"),
        ],
        responses={(200, "application/octet-stream"): bytes},
        summary="Export business report (CSV / XLSX / PDF)",
        tags=["Reports"],
    )
    def get(self, request: Request) -> HttpResponse:
        report_type = request.query_params.get("report_type", "sales")
        export_format = request.query_params.get("export_format", "csv").lower()
        content, content_type, filename = export_report(
            organization=request.user.organization,
            report_type=report_type,
            export_format=export_format,
            start_date=request.query_params.get("start_date"),
            end_date=request.query_params.get("end_date"),
        )
        response = HttpResponse(content, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
