"""Report data assembly and CSV, Excel (XLSX), and PDF export generators."""
import csv
from io import BytesIO, StringIO
from typing import Any

from django.apps import apps
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.analytics.services import get_product_performance, get_sales_analytics
from apps.customers.selectors import get_customers_with_metrics
from apps.inventory.models import Inventory
from apps.orders.models import Order, OrderStatus
from common.exceptions import BusinessLogicError

VALID_REPORT_TYPES = {"sales", "revenue", "inventory", "customers", "forecasting"}
VALID_EXPORT_FORMATS = {"csv", "xlsx", "pdf"}


def _build_report_dataset(
    *,
    organization,
    report_type: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[str, list[str], list[list[Any]]]:
    if report_type not in VALID_REPORT_TYPES:
        raise BusinessLogicError(f"Invalid report_type '{report_type}'.")

    currency = getattr(organization, "currency", "USD") or "USD"

    if report_type == "sales":
        analytics = get_sales_analytics(
            organization_id=organization.id,
            granularity="daily",
            start_date=start_date,
            end_date=end_date,
        )
        orders_qs = Order.objects.for_organization(organization.id).exclude(status=OrderStatus.CANCELLED)
        if start_date:
            orders_qs = orders_qs.filter(ordered_at__date__gte=start_date)
        if end_date:
            orders_qs = orders_qs.filter(ordered_at__date__lte=end_date)
        rows = [
            [
                o.order_number,
                o.ordered_at.strftime("%Y-%m-%d"),
                o.customer.name,
                o.status,
                o.payment_status,
                f"{o.subtotal:.2f}",
                f"{o.discount_amount:.2f}",
                f"{o.tax_amount:.2f}",
                f"{o.total_amount:.2f}",
            ]
            for o in orders_qs.select_related("customer").order_by("-ordered_at")[:500]
        ]
        title = f"Sales Report ({analytics['start_date']} to {analytics['end_date']})"
        headers = ["Order #", "Date", "Customer", "Status", "Payment", f"Subtotal ({currency})", "Discount", "Tax", f"Total ({currency})"]
        return title, headers, rows

    if report_type == "revenue":
        products = get_product_performance(
            organization_id=organization.id,
            start_date=start_date,
            end_date=end_date,
            limit=200,
        )
        rows = [
            [
                p["sku"],
                p["product_name"],
                p["category_name"],
                p["units_sold"],
                f"{p['revenue']:.2f}",
                f"{p['cogs']:.2f}",
                f"{p['gross_profit']:.2f}",
                f"{p['profit_margin_pct']:.2f}%",
            ]
            for p in products
        ]
        return (
            "Revenue & Profit Margin Report",
            ["SKU", "Product", "Category", "Units Sold", f"Revenue ({currency})", f"COGS ({currency})", f"Gross Profit ({currency})", "Margin %"],
            rows,
        )

    if report_type == "inventory":
        inv_qs = (
            Inventory.objects.for_organization(organization.id)
            .select_related("product", "product__category")
            .order_by("product__name")
        )
        rows = [
            [
                inv.product.sku,
                inv.product.name,
                inv.product.category.name,
                inv.quantity_on_hand,
                inv.low_stock_threshold,
                "LOW STOCK" if inv.is_low_stock else "HEALTHY",
                f"{inv.product.cost_price:.2f}",
                f"{(inv.quantity_on_hand * inv.product.cost_price):.2f}",
                f"{(inv.quantity_on_hand * inv.product.selling_price):.2f}",
            ]
            for inv in inv_qs
        ]
        return (
            "Inventory Valuation & Stock Report",
            ["SKU", "Product", "Category", "On Hand", "Reorder Level", "Status", "Unit Cost", f"Cost Value ({currency})", f"Retail Value ({currency})"],
            rows,
        )

    if report_type == "customers":
        cust_qs = get_customers_with_metrics(organization.id)
        rows = [
            [
                c.name,
                c.company_name or "-",
                c.email or "-",
                c.segment,
                c.total_orders,
                "Yes" if c.total_orders >= 2 else "No",
                f"{c.total_spent:.2f}",
            ]
            for c in cust_qs
        ]
        return (
            "Customer Intelligence Report",
            ["Customer", "Company", "Email", "Segment", "Total Orders", "Repeat Buyer", f"Total Spent ({currency})"],
            rows,
        )

    # Forecasting report (connects seamlessly to Phase 6 Forecasting models)
    rows: list[list[Any]] = []
    if apps.is_installed("apps.forecasting"):
        Forecast = apps.get_model("forecasting", "Forecast")
        latest_forecasts = (
            Forecast.objects.filter(organization_id=organization.id)
            .select_related("forecast_run", "forecast_run__selected_model", "product")
            .order_by("forecast_date")[:500]
        )
        for fc in latest_forecasts:
            rows.append(
                [
                    fc.forecast_date.isoformat(),
                    fc.product.sku if fc.product else "ALL_ORG",
                    fc.forecast_run.selected_model.algorithm if fc.forecast_run.selected_model else "-",
                    f"{fc.predicted_value:.2f}",
                    f"{fc.lower_bound:.2f}" if fc.lower_bound is not None else "-",
                    f"{fc.upper_bound:.2f}" if fc.upper_bound is not None else "-",
                ]
            )
    return (
        "AI/ML Sales Forecast Report",
        ["Forecast Date", "Scope / SKU", "Selected Model", f"Predicted ({currency})", "Lower Bound", "Upper Bound"],
        rows,
    )


def render_csv(headers: list[str], rows: list[list[Any]]) -> bytes:
    """Render report rows as UTF-8 CSV bytes."""
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(headers)
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def render_xlsx(title: str, headers: list[str], rows: list[list[Any]]) -> bytes:
    """Render report rows as a styled Excel (.xlsx) workbook."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Report"

    ws.append([title])
    ws["A1"].font = Font(bold=True, size=13)
    ws.append([])
    ws.append(headers)

    header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    for cell in ws[3]:
        cell.fill = header_fill
        cell.font = header_font

    for row in rows:
        ws.append(row)

    for col in ws.columns:
        max_len = max((len(str(cell.value or "")) for cell in col), default=10)
        ws.column_dimensions[col[0].column_letter].width = min(max(max_len + 3, 12), 40)

    output = BytesIO()
    wb.save(output)
    return output.getvalue()


def render_pdf(title: str, organization_name: str, headers: list[str], rows: list[list[Any]]) -> bytes:
    """Render report rows as a formatted landscape PDF document."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(LETTER), title=title)
    styles = getSampleStyleSheet()
    elements = [
        Paragraph(f"<b>{organization_name}</b> — {title}", styles["Heading2"]),
        Paragraph(f"Generated: {timezone.now().strftime('%Y-%m-%d %H:%M UTC')}", styles["Normal"]),
        Spacer(1, 12),
    ]

    table_rows = [headers] + (rows if rows else [["No records available for the selected criteria."] + [""] * (len(headers) - 1)])
    table = Table(table_rows, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    return buffer.getvalue()


def export_report(
    *,
    organization,
    report_type: str,
    export_format: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> tuple[bytes, str, str]:
    """Build report data and serialize to CSV, XLSX, or PDF bytes."""
    if export_format not in VALID_EXPORT_FORMATS:
        raise BusinessLogicError(f"Unsupported export_format '{export_format}'. Choose csv, xlsx, or pdf.")

    title, headers, rows = _build_report_dataset(
        organization=organization,
        report_type=report_type,
        start_date=start_date,
        end_date=end_date,
    )

    filename = f"{report_type}-report-{timezone.now().strftime('%Y%m%d')}.{export_format}"
    if export_format == "csv":
        return render_csv(headers, rows), "text/csv; charset=utf-8", filename
    if export_format == "xlsx":
        return (
            render_xlsx(title, headers, rows),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            filename,
        )
    return (
        render_pdf(title, organization.name, headers, rows),
        "application/pdf",
        filename,
    )
