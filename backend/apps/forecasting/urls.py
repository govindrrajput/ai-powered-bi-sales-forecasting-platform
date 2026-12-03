"""URL routing for AI/ML forecasting endpoints."""
from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.forecasting.views import ActualVsPredictedView, ForecastRunViewSet, ForecastViewSet, MLModelViewSet

router = DefaultRouter()
router.register("runs", ForecastRunViewSet, basename="forecast-run")
router.register("forecasts", ForecastViewSet, basename="forecast")
router.register("models", MLModelViewSet, basename="ml-model")

urlpatterns = [
    path("actual-vs-predicted/", ActualVsPredictedView.as_view(), name="forecast-actual-vs-predicted"),
    path("", include(router.urls)),
]
