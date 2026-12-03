"""Root URL configuration for API v1 and documentation."""
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from apps.accounts.urls import auth_urlpatterns, user_urlpatterns
from apps.analytics.views import DashboardSummaryView
from apps.catalog.urls import category_urlpatterns, product_urlpatterns
from apps.inventory.urls import inventory_urlpatterns, movement_urlpatterns
from apps.suppliers.urls import purchase_urlpatterns, supplier_urlpatterns
from common.views import HealthCheckView

api_v1_patterns = [
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("schema/", SpectacularAPIView.as_view(), name="openapi-schema"),
    path("docs/", SpectacularSwaggerView.as_view(url_name="openapi-schema"), name="swagger-ui"),
    path("redoc/", SpectacularRedocView.as_view(url_name="openapi-schema"), name="redoc"),
    path("auth/", include(auth_urlpatterns)),
    path("users/", include(user_urlpatterns)),
    path("organizations/", include("apps.organizations.urls")),
    path("audit-logs/", include("apps.audit.urls")),
    path("categories/", include(category_urlpatterns)),
    path("products/", include(product_urlpatterns)),
    path("customers/", include("apps.customers.urls")),
    path("suppliers/", include(supplier_urlpatterns)),
    path("purchases/", include(purchase_urlpatterns)),
    path("inventory/", include(inventory_urlpatterns)),
    path("stock-movements/", include(movement_urlpatterns)),
    path("orders/", include("apps.orders.urls")),
    path("dashboard/summary/", DashboardSummaryView.as_view(), name="dashboard-summary"),
    path("analytics/", include("apps.analytics.urls")),
    path("reports/", include("apps.reports.urls")),
    path("forecasting/", include("apps.forecasting.urls")),
    path("notifications/", include("apps.notifications.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include(api_v1_patterns)),
]
