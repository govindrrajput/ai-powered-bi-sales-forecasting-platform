"""URL routing for dashboard summary and analytics endpoints."""
from django.urls import path

from apps.analytics.views import (
    CategoryPerformanceView,
    CustomerPatternAnalyticsView,
    ProductPerformanceView,
    RevenueMarginAnalyticsView,
    SalesAnalyticsView,
)

urlpatterns = [
    path("sales/", SalesAnalyticsView.as_view(), name="analytics-sales"),
    path("revenue-margins/", RevenueMarginAnalyticsView.as_view(), name="analytics-revenue-margins"),
    path("categories/", CategoryPerformanceView.as_view(), name="analytics-categories"),
    path("products/", ProductPerformanceView.as_view(), name="analytics-products"),
    path("customers/", CustomerPatternAnalyticsView.as_view(), name="analytics-customers"),
]
