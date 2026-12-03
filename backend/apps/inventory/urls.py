"""URL routes for inventory and stock movements."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.inventory.views import InventoryViewSet, StockMovementViewSet

inventory_router = DefaultRouter()
inventory_router.register("", InventoryViewSet, basename="inventory")

movement_router = DefaultRouter()
movement_router.register("", StockMovementViewSet, basename="stock-movement")

inventory_urlpatterns = [path("", include(inventory_router.urls))]
movement_urlpatterns = [path("", include(movement_router.urls))]
