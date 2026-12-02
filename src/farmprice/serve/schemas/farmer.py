"""Farmer onboarding, authentication, and profile schemas."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class FarmerRegisterRequest(BaseModel):
    """Payload for farmer registration and initial onboarding."""

    user_id: str = Field(..., min_length=2, max_length=128)
    display_name: Optional[str] = Field(default=None, max_length=128)
    phone_or_email: Optional[str] = Field(default=None, max_length=128)
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)
    preferred_language: str = Field("gu", pattern="^(gu|hi|en)$")
    district: Optional[str] = Field(default=None, max_length=64)
    preferred_markets: list[str] = Field(default_factory=list, max_length=10)
    crops_grown: list[str] = Field(default_factory=list, max_length=10)
    consent_given: bool
    enable_notifications: bool = False
    notification_channel: str = Field("telegram", pattern="^(telegram|whatsapp)$")
    channel_target: Optional[str] = Field(default=None, max_length=128)


class FarmerLoginRequest(BaseModel):
    """Credentials payload for issuing a bearer access token."""

    identifier: str = Field(..., min_length=1, max_length=128)
    password: str = Field(..., min_length=6, max_length=128)


class AuthTokenResponse(BaseModel):
    """Bearer access token response."""

    access_token: str
    token_type: str = "bearer"
    user_id: str
    role: str = "farmer"


class FarmerProfileUpdateRequest(BaseModel):
    """Payload for updating farmer profile, storage, and transport preferences."""

    user_id: Optional[str] = Field(default=None, min_length=1, max_length=128)
    display_name: Optional[str] = Field(default=None, max_length=128)
    preferred_language: Optional[str] = Field(default=None, pattern="^(gu|hi|en)$")
    district: Optional[str] = Field(default=None, max_length=64)
    preferred_markets: Optional[list[str]] = Field(default=None, max_length=10)
    crops_grown: Optional[list[str]] = Field(default=None, max_length=10)
    vehicle_type: Optional[str] = Field(default=None, max_length=64)
    storage_available: Optional[bool] = None
    storage_capacity_quintals: Optional[float] = Field(default=None, ge=0)
    storage_cost_per_quintal_per_week: Optional[float] = Field(default=None, ge=0)
    onboarding_completed: Optional[bool] = None
