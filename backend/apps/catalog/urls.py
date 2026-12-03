"""URL routing for categories and products."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.catalog.views import CategoryViewSet, ProductViewSet

category_router = DefaultRouter()
category_router.register("", CategoryViewSet, basename="category")

product_router = DefaultRouter()
product_router.register("", ProductViewSet, basename="product")

category_urlpatterns = [path("", include(category_router.urls))]
product_urlpatterns = [path("", include(product_router.urls))]
