"""Recommendation and decision-support request schemas."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class RecommendationRequest(BaseModel):
    """Validated farmer context for personalized selling advice."""

    user_id: Optional[str] = Field(default=None, max_length=128)
    crop: str = Field(..., min_length=1, max_length=64)
    current_market: str = Field(..., min_length=1, max_length=128)
    horizon_days: int = Field(7, ge=1, le=90)
    harvest_quantity_quintals: Optional[float] = Field(default=None, gt=0)
    crop_quality: Optional[str] = Field(default=None, max_length=64)
    harvest_date: Optional[str] = Field(default=None, max_length=16)
    storage_available: Optional[bool] = None
    storage_capacity_quintals: Optional[float] = Field(default=None, ge=0)
    storage_cost_per_quintal_per_week: Optional[float] = Field(default=None, ge=0)
    transport_cost_per_quintal: Optional[float] = Field(default=None, ge=0)
    expected_selling_expenses_per_quintal: Optional[float] = Field(default=None, ge=0)
    immediate_cash_required: bool = False
    crop_perishability: Optional[str] = Field(default=None, pattern="^(low|medium|high)$")
    spoilage_rate_per_week: Optional[float] = Field(default=None, ge=0, le=1)
    max_waiting_days: Optional[int] = Field(default=None, ge=0, le=180)
    farmer_lat: Optional[float] = Field(default=None, ge=-90, le=90)
    farmer_lon: Optional[float] = Field(default=None, ge=-180, le=180)
    vehicle_type: Optional[str] = Field(default=None, max_length=64)
    as_of_date: Optional[str] = Field(default=None, max_length=16)
    consent_given: bool = False
    include_nearby_mandis: bool = True
    lang: str = Field("gu", pattern="^(gu|hi|en)$")
