"""Alert and notification subscription schemas."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class AlertSubscribeRequest(BaseModel):
    """Payload for subscribing a farmer to market intelligence alerts."""

    user_id: str = Field(..., min_length=1, max_length=128)
    crop: str = Field(..., min_length=1, max_length=64)
    market: str = Field(..., min_length=1, max_length=128)
    lang: str = Field("gu", min_length=2, max_length=5)
    channel: str = Field("telegram", pattern="^(telegram|whatsapp)$")
    channel_target: Optional[str] = Field(default=None, max_length=128)
    consent_given: bool
    enabled: bool = True
    price_increase_pct: float = Field(8.0, ge=0.5, le=100.0)
    price_decrease_pct: float = Field(-6.0, ge=-100.0, le=-0.5)
    better_mandi_net_gain_pct: float = Field(5.0, ge=0.5, le=100.0)
    high_uncertainty_width_pct: float = Field(25.0, ge=5.0, le=200.0)
    stale_days: int = Field(3, ge=1, le=30)
    cooldown_hours: int = Field(24, ge=1, le=168)
    enabled_alert_types: Optional[list[str]] = None


class AlertPreferencesUpdateRequest(BaseModel):
    """Payload for updating existing alert thresholds and preferences."""

    user_id: str = Field(..., min_length=1, max_length=128)
    crop: Optional[str] = Field(default=None, min_length=1, max_length=64)
    market: Optional[str] = Field(default=None, min_length=1, max_length=128)
    lang: Optional[str] = Field(default=None, min_length=2, max_length=5)
    channel: Optional[str] = Field(default=None, pattern="^(telegram|whatsapp)$")
    channel_target: Optional[str] = Field(default=None, max_length=128)
    enabled: Optional[bool] = None
    price_increase_pct: Optional[float] = Field(default=None, ge=0.5, le=100.0)
    price_decrease_pct: Optional[float] = Field(default=None, ge=-100.0, le=-0.5)
    better_mandi_net_gain_pct: Optional[float] = Field(default=None, ge=0.5, le=100.0)
    high_uncertainty_width_pct: Optional[float] = Field(default=None, ge=5.0, le=200.0)
    stale_days: Optional[int] = Field(default=None, ge=1, le=30)
    cooldown_hours: Optional[int] = Field(default=None, ge=1, le=168)
    enabled_alert_types: Optional[list[str]] = None
