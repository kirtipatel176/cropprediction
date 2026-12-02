"""Pydantic request and response schemas for FarmPrice Advisor API."""

from farmprice.serve.schemas.advice import RecommendationRequest
from farmprice.serve.schemas.common import ConsentRequest, PaginationMeta
from farmprice.serve.schemas.farmer import (
    AuthTokenResponse,
    FarmerLoginRequest,
    FarmerProfileUpdateRequest,
    FarmerRegisterRequest,
)
from farmprice.serve.schemas.notifications import (
    AlertPreferencesUpdateRequest,
    AlertSubscribeRequest,
)

__all__ = [
    "AlertPreferencesUpdateRequest",
    "AlertSubscribeRequest",
    "AuthTokenResponse",
    "ConsentRequest",
    "FarmerLoginRequest",
    "FarmerProfileUpdateRequest",
    "FarmerRegisterRequest",
    "PaginationMeta",
    "RecommendationRequest",
]
