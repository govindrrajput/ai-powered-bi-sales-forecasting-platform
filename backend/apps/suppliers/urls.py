"""URL routes for suppliers and purchase records."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.suppliers.views import PurchaseRecordViewSet, SupplierViewSet

supplier_router = DefaultRouter()
supplier_router.register("", SupplierViewSet, basename="supplier")

purchase_router = DefaultRouter()
purchase_router.register("", PurchaseRecordViewSet, basename="purchase")

supplier_urlpatterns = [path("", include(supplier_router.urls))]
purchase_urlpatterns = [path("", include(purchase_router.urls))]
