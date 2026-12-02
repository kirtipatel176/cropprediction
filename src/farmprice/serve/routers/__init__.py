"""FastAPI routers for FarmPrice Advisor."""

from farmprice.serve.routers.advice import router as advice_router
from farmprice.serve.routers.crops import router as crops_router
from farmprice.serve.routers.farmer import router as farmer_router
from farmprice.serve.routers.forecast import router as forecast_router
from farmprice.serve.routers.health import router as health_router
from farmprice.serve.routers.intelligence import router as intelligence_router
from farmprice.serve.routers.markets import router as markets_router
from farmprice.serve.routers.nationwide import router as nationwide_router
from farmprice.serve.routers.notifications import router as notifications_router
from farmprice.serve.routers.prices import router as prices_router

__all__ = [
    "advice_router",
    "crops_router",
    "farmer_router",
    "forecast_router",
    "health_router",
    "intelligence_router",
    "markets_router",
    "nationwide_router",
    "notifications_router",
    "prices_router",
]
