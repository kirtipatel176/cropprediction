"""Database schema (SQLAlchemy 2.0) and persistence store for FarmPrice Advisor.

Supports PostgreSQL in production (via DATABASE_URL) and SQLite for local
development and testing. Implements normalized models across all 17 domain
entities while preserving backward-compatible Phase 4 interfaces and avoiding
duplicate forecast storage via foreign-key provenance links.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Optional

import pandas as pd
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

CROP_LOCALIZATION: dict[str, dict[str, str]] = {
    "Onion": {"gu": "ડુંગળી", "hi": "प्याज़"},
    "Potato": {"gu": "બટાકા", "hi": "आलू"},
    "Tomato": {"gu": "ટામેટા", "hi": "टमाटर"},
}

MARKET_LOCALIZATION: dict[str, dict[str, str]] = {
    "gj_dahod_veg_market_apmc": {"gu": "દાહોદ (શાકભાજી માર્કેટ) APMC", "hi": "दाहोद (सब्जी मंडी) APMC"},
    "gj_surat_apmc": {"gu": "સુરત APMC", "hi": "सूरत APMC"},
    "gj_kapadvanj_apmc": {"gu": "કપડવંજ APMC", "hi": "कपड़वंज APMC"},
    "gj_rajkot_veg_sub_yard_apmc": {
        "gu": "રાજકોટ (શાકભાજી સબ યાર્ડ) APMC",
        "hi": "राजकोट (सब्जी सब यार्ड) APMC",
    },
    "gj_mehsana_veg_apmc": {"gu": "મહેસાણા (શાકભાજી) APMC", "hi": "मेहसाणा (सब्जी) APMC"},
    "gj_porbandar_apmc": {"gu": "પોરબંદર APMC", "hi": "पोरबंदर APMC"},
    "gj_padra_apmc": {"gu": "પાદરા APMC", "hi": "पादरा APMC"},
    "gj_deesa_veg_yard_apmc": {"gu": "ડીસા (શાકભાજી યાર્ડ) APMC", "hi": "डीसा (सब्जी यार्ड) APMC"},
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    """SQLAlchemy declarative base."""


# 1. Users
class UserORM(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    phone_or_email: Mapped[Optional[str]] = mapped_column(String(128), unique=True, index=True)
    display_name: Mapped[Optional[str]] = mapped_column(String(128))
    password_hash: Mapped[Optional[str]] = mapped_column(String(256))
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="farmer")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


# 2. Farmer Profiles
class FarmerProfileORM(Base):
    __tablename__ = "farmer_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("users.user_id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    preferred_language: Mapped[str] = mapped_column(String(8), nullable=False, default="gu")
    district: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    preferred_markets_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    crops_grown_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    onboarding_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


# 3. Crops
class CropORM(Base):
    __tablename__ = "crops"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name_en: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    name_gu: Mapped[str] = mapped_column(String(64), nullable=False)
    name_hi: Mapped[str] = mapped_column(String(64), nullable=False)
    perishability: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    spoilage_rate_per_week: Mapped[float] = mapped_column(Float, nullable=False, default=0.015)
    storage_cost_per_quintal_per_week: Mapped[float] = mapped_column(
        Float, nullable=False, default=25.0
    )
    max_safe_holding_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


# 4. Crop Varieties
class CropVarietyORM(Base):
    __tablename__ = "crop_varieties"
    __table_args__ = (UniqueConstraint("crop_id", "name", name="uq_crop_variety"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    crop_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("crops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


# 5. Markets
class MarketORM(Base):
    __tablename__ = "markets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    market_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    name_gu: Mapped[Optional[str]] = mapped_column(String(128))
    name_hi: Mapped[Optional[str]] = mapped_column(String(128))
    district: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    state: Mapped[str] = mapped_column(String(64), nullable=False, default="Gujarat")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


# 6. Market Coordinates
class MarketCoordinateORM(Base):
    __tablename__ = "market_coordinates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    market_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("markets.market_id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    latitude: Mapped[Optional[float]] = mapped_column(Float)
    longitude: Mapped[Optional[float]] = mapped_column(Float)
    coordinate_source: Mapped[str] = mapped_column(
        String(64), nullable=False, default="open-meteo-geocoding"
    )
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="verified")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


# 7. Historical Prices
class HistoricalPriceORM(Base):
    __tablename__ = "historical_prices"
    __table_args__ = (
        UniqueConstraint(
            "price_date",
            "market_id",
            "crop_id",
            "variety_name",
            "grade",
            name="uq_hist_price_obs",
        ),
        Index("ix_hist_price_lookup", "crop_id", "market_id", "price_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    price_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    market_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("markets.market_id", ondelete="CASCADE"), nullable=False, index=True
    )
    crop_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("crops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    variety_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("crop_varieties.id", ondelete="SET NULL"), nullable=True
    )
    variety_name: Mapped[str] = mapped_column(String(64), nullable=False, default="Other")
    grade: Mapped[str] = mapped_column(String(64), nullable=False, default="FAQ")
    min_price: Mapped[Optional[float]] = mapped_column(Float)
    max_price: Mapped[Optional[float]] = mapped_column(Float)
    modal_price: Mapped[float] = mapped_column(Float, nullable=False)
    arrivals: Mapped[Optional[float]] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="Rs./Quintal")
    data_quality_flag: Mapped[str] = mapped_column(String(32), nullable=False, default="ok")
    price_source: Mapped[str] = mapped_column(
        String(64), nullable=False, default="huggingface_mandi"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


# 8. Weather Observations
class WeatherObservationORM(Base):
    __tablename__ = "weather_observations"
    __table_args__ = (UniqueConstraint("obs_date", "market_id", name="uq_weather_obs"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    obs_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    market_id: Mapped[str] = mapped_column(
        String(128), ForeignKey("markets.market_id", ondelete="CASCADE"), nullable=False, index=True
    )
    rain_mm: Mapped[Optional[float]] = mapped_column(Float)
    temperature_max: Mapped[Optional[float]] = mapped_column(Float)
    temperature_min: Mapped[Optional[float]] = mapped_column(Float)
    temperature_mean: Mapped[Optional[float]] = mapped_column(Float)
    weather_source: Mapped[str] = mapped_column(
        String(128), nullable=False, default="open_meteo_archive"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


# 10. Model Versions (defined before Forecasts for FK ordering)
class ModelVersionORM(Base):
    __tablename__ = "model_versions"
    __table_args__ = (
        Index("ix_model_crop_mkt_h", "crop", "market_id", "horizon_days", "is_production"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_tag: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    crop: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    market_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    model_type: Mapped[str] = mapped_column(String(64), nullable=False, default="lightgbm")
    artifact_path: Mapped[str] = mapped_column(String(256), nullable=False)
    data_version: Mapped[str] = mapped_column(String(64), nullable=False)
    validation_mae: Mapped[Optional[float]] = mapped_column(Float)
    holdout_mae: Mapped[Optional[float]] = mapped_column(Float)
    holdout_smape: Mapped[Optional[float]] = mapped_column(Float)
    is_production: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    metrics_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


# 9. Forecasts (cached forecast & uncertainty provenance)
class ForecastORM(Base):
    __tablename__ = "forecasts"
    __table_args__ = (
        UniqueConstraint(
            "crop",
            "market_id",
            "horizon_days",
            "data_date",
            "model_version",
            name="uq_forecast_cache",
        ),
        Index("ix_forecast_lookup", "crop", "market_id", "horizon_days", "data_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    crop_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("crops.id", ondelete="SET NULL"), nullable=True
    )
    crop: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    market_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    market_name: Mapped[str] = mapped_column(String(128), nullable=False)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    data_date: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    current_price: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_price: Mapped[float] = mapped_column(Float, nullable=False)
    lower_bound: Mapped[float] = mapped_column(Float, nullable=False)
    upper_bound: Mapped[float] = mapped_column(Float, nullable=False)
    expected_change_pct: Mapped[float] = mapped_column(Float, nullable=False)
    interval_width_pct: Mapped[float] = mapped_column(Float, nullable=False)
    nominal_coverage: Mapped[float] = mapped_column(Float, nullable=False, default=0.80)
    empirical_coverage: Mapped[Optional[float]] = mapped_column(Float)
    historical_error_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    reliability: Mapped[str] = mapped_column(String(32), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    days_since_update: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    model_version: Mapped[str] = mapped_column(String(128), nullable=False)
    model_version_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True
    )
    dataset_version: Mapped[Optional[str]] = mapped_column(String(64))
    payload_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


# 17a. User Consents (backward compatible) + 17b. Consent Audit Records
class UserConsentORM(Base):
    __tablename__ = "user_consents"

    user_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    consented: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    lang: Mapped[str] = mapped_column(String(8), nullable=False, default="gu")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ConsentRecordORM(Base):
    __tablename__ = "consent_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    consent_type: Mapped[str] = mapped_column(String(64), nullable=False, default="data_and_alerts")
    consented: Mapped[bool] = mapped_column(Boolean, nullable=False)
    consent_version: Mapped[str] = mapped_column(String(32), nullable=False, default="v1")
    lang: Mapped[str] = mapped_column(String(8), nullable=False, default="gu")
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


# 11. Farmer Preferences
class FarmerPreferenceORM(Base):
    __tablename__ = "farmer_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    preferred_crop: Mapped[Optional[str]] = mapped_column(String(64))
    preferred_market: Mapped[Optional[str]] = mapped_column(String(128))
    lang: Mapped[str] = mapped_column(String(8), nullable=False, default="gu")
    vehicle_type: Mapped[Optional[str]] = mapped_column(String(64))
    immediate_cash_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    max_waiting_days: Mapped[Optional[int]] = mapped_column(Integer)
    location_hash: Mapped[Optional[str]] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class FarmerStorageInfoORM(Base):
    __tablename__ = "farmer_storage_info"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    storage_available: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    storage_capacity_quintals: Mapped[Optional[float]] = mapped_column(Float)
    storage_cost_per_quintal_per_week: Mapped[Optional[float]] = mapped_column(Float)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class TransportationEstimateORM(Base):
    __tablename__ = "transportation_estimates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    origin_market: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    destination_market: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    vehicle_type: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity_quintals: Mapped[float] = mapped_column(Float, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    road_distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    transport_cost_per_quintal: Mapped[float] = mapped_column(Float, nullable=False)
    total_expenses_per_quintal: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


# 13. Mandi Comparisons
class MandiComparisonORM(Base):
    __tablename__ = "mandi_comparisons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    crop: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    variety: Mapped[Optional[str]] = mapped_column(String(64))
    as_of_date: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    quantity_quintals: Mapped[float] = mapped_column(Float, nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(64), nullable=False)
    best_market: Mapped[Optional[str]] = mapped_column(String(128))
    best_net_value: Mapped[Optional[float]] = mapped_column(Float)
    results_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


# 14. Anomaly Records
class PriceAnomalyORM(Base):
    __tablename__ = "price_anomalies"
    __table_args__ = (
        UniqueConstraint("market", "crop", "detection_date", "anomaly_type", name="uq_anomaly_obs"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    market: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    crop: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    detection_date: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    observed_price: Mapped[float] = mapped_column(Float, nullable=False)
    expected_low: Mapped[float] = mapped_column(Float, nullable=False)
    expected_high: Mapped[float] = mapped_column(Float, nullable=False)
    deviation_percentage: Mapped[float] = mapped_column(Float, nullable=False)
    anomaly_type: Mapped[str] = mapped_column(String(64), nullable=False)
    detection_method: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    classification: Mapped[str] = mapped_column(String(64), nullable=False)
    investigation_status: Mapped[str] = mapped_column(String(64), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class RiskAnalysisORM(Base):
    __tablename__ = "risk_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    crop: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    market: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    forecast_horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    data_date: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    current_price: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_price: Mapped[float] = mapped_column(Float, nullable=False)
    lower_bound: Mapped[float] = mapped_column(Float, nullable=False)
    upper_bound: Mapped[float] = mapped_column(Float, nullable=False)
    nominal_coverage: Mapped[float] = mapped_column(Float, nullable=False)
    empirical_coverage: Mapped[Optional[float]] = mapped_column(Float)
    historical_error_json: Mapped[str] = mapped_column(Text, nullable=False)
    reliability: Mapped[str] = mapped_column(String(32), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False)
    model_version: Mapped[str] = mapped_column(String(128), nullable=False)
    dataset_version: Mapped[Optional[str]] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


# 12. Recommendations
class RecommendationORM(Base):
    __tablename__ = "recommendations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    risk_analysis_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("risk_analyses.id", ondelete="SET NULL"), nullable=True
    )
    forecast_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("forecasts.id", ondelete="SET NULL"), nullable=True
    )
    crop: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    current_market: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)
    recommendation: Mapped[str] = mapped_column(String(64), nullable=False)
    current_net_value: Mapped[Optional[float]] = mapped_column(Float)
    expected_future_net_value: Mapped[Optional[float]] = mapped_column(Float)
    estimated_incremental_value: Mapped[Optional[float]] = mapped_column(Float)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    forecast_reliability: Mapped[str] = mapped_column(String(32), nullable=False)
    model_version: Mapped[Optional[str]] = mapped_column(String(128))
    dataset_version: Mapped[Optional[str]] = mapped_column(String(64))
    payload_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class RecommendationExplanationORM(Base):
    __tablename__ = "recommendation_explanations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recommendation_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("recommendations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model_version: Mapped[str] = mapped_column(String(128), nullable=False)
    farmer_summary_en: Mapped[str] = mapped_column(Text, nullable=False)
    farmer_summary_gu: Mapped[str] = mapped_column(Text, nullable=False)
    drivers_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


# 15. Notification Subscriptions
class AlertSubscriptionORM(Base):
    __tablename__ = "alert_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    crop: Mapped[str] = mapped_column(String(64), nullable=False)
    market: Mapped[str] = mapped_column(String(128), nullable=False)
    lang: Mapped[str] = mapped_column(String(8), nullable=False, default="gu")
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="telegram")
    channel_target: Mapped[Optional[str]] = mapped_column(String(128))
    consent_given: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    preferences_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


# 16. Notification History
class NotificationHistoryORM(Base):
    __tablename__ = "notification_history"
    __table_args__ = (Index("ix_notif_user_dedup", "user_id_hash", "dedup_key"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    user_id_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False)
    crop: Mapped[str] = mapped_column(String(64), nullable=False)
    market: Mapped[str] = mapped_column(String(128), nullable=False)
    channel: Mapped[str] = mapped_column(String(32), nullable=False, default="telegram")
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    dedup_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    delivery_status: Mapped[str] = mapped_column(String(32), nullable=False)
    delivery_error: Mapped[Optional[str]] = mapped_column(Text)
    message_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


# 18. Pipeline Execution Logs
class PipelineRunORM(Base):
    __tablename__ = "pipeline_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pipeline_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    stage: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    records_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    dataset_version: Mapped[Optional[str]] = mapped_column(String(64))
    details_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


# 19. LGD Geographical States & UTs (36 total: 28 States + 8 UTs)
class GeoStateORM(Base):
    __tablename__ = "geo_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lgd_code: Mapped[str] = mapped_column(String(8), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    state_type: Mapped[str] = mapped_column(String(32), nullable=False)
    iso_code: Mapped[Optional[str]] = mapped_column(String(16))
    kaggle_aliases_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    has_price_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    district_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    price_district_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    market_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    commodity_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_date: Mapped[Optional[str]] = mapped_column(String(16))
    last_date: Mapped[Optional[str]] = mapped_column(String(16))


# 20. LGD Geographical Districts
class GeoDistrictORM(Base):
    __tablename__ = "geo_districts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    district_lgd_code: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True
    )
    state_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    state_lgd_code: Mapped[Optional[str]] = mapped_column(String(8), index=True)
    district_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    kaggle_district_names_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    has_price_data: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    market_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    commodity_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_date: Mapped[Optional[str]] = mapped_column(String(16))
    last_date: Mapped[Optional[str]] = mapped_column(String(16))


# 21. Nationwide Commodity Master Metadata
class CommodityMasterORM(Base):
    __tablename__ = "commodity_masters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    original_name: Mapped[str] = mapped_column(String(128), nullable=False)
    canonical_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    source_commodity_code: Mapped[Optional[int]] = mapped_column(Integer)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="Unclassified", index=True)
    alias_names_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    varieties_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    grades_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    total_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    suspicious_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_date: Mapped[Optional[str]] = mapped_column(String(16))
    last_date: Mapped[Optional[str]] = mapped_column(String(16))
    distinct_dates: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    state_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    district_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    market_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    available_states_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    data_quality_status: Mapped[str] = mapped_column(String(32), nullable=False, default="verified")
    forecast_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    forecast_eligibility_reason: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    is_pilot_crop: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


# 22. Nationwide Market Master Metadata
class MarketMasterMetaORM(Base):
    __tablename__ = "market_master_meta"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    market_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    original_market_name: Mapped[str] = mapped_column(String(128), nullable=False)
    state_lgd_code: Mapped[Optional[str]] = mapped_column(String(8), index=True)
    district_lgd_code: Mapped[Optional[str]] = mapped_column(String(64), index=True)
    aliases_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    commodity_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    reporting_dates: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_date: Mapped[Optional[str]] = mapped_column(String(16))
    last_date: Mapped[Optional[str]] = mapped_column(String(16))
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="auto_normalized_review")


# 23. Dataset Source File Inventory
class DatasetSourceFileORM(Base):
    __tablename__ = "dataset_source_files"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    dataset_id: Mapped[str] = mapped_column(String(128), nullable=False)
    dataset_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    relative_path: Mapped[str] = mapped_column(String(256), unique=True, nullable=False)
    file_format: Mapped[str] = mapped_column(String(16), nullable=False)
    size_bytes: Mapped[Optional[int]] = mapped_column(Integer)
    sha256: Mapped[Optional[str]] = mapped_column(String(128))
    row_count: Mapped[Optional[int]] = mapped_column(Integer)
    readable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="processed")


# 24. Forecast Eligibility & Model Readiness
class ForecastEligibilityORM(Base):
    __tablename__ = "forecast_eligibility"
    __table_args__ = (
        UniqueConstraint("commodity_name", "market_id", name="uq_forecast_elig_pair"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    commodity_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    market_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    state_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    district_name: Mapped[str] = mapped_column(String(128), nullable=False)
    market_name: Mapped[str] = mapped_column(String(128), nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    distinct_dates: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    first_date: Mapped[Optional[str]] = mapped_column(String(16))
    last_date: Mapped[Optional[str]] = mapped_column(String(16))
    eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="insufficient_data")
    reason: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    model_version: Mapped[Optional[str]] = mapped_column(String(64))
    mae: Mapped[Optional[float]] = mapped_column(Float)
    rmse: Mapped[Optional[float]] = mapped_column(Float)
    naive_mae: Mapped[Optional[float]] = mapped_column(Float)
    directional_accuracy: Mapped[Optional[float]] = mapped_column(Float)
    pi_coverage: Mapped[Optional[float]] = mapped_column(Float)


def hash_user_id(user_id: str) -> str:
    """Create a deterministic pseudonymized user key so PII is not duplicated in logs/history."""
    return hashlib.sha256(user_id.encode("utf-8")).hexdigest()[:24]


class DatabaseStore:
    """SQLAlchemy-backed persistence store compatible with PostgreSQL and SQLite."""

    def __init__(
        self, database_url: str = "sqlite:///:memory:", create_tables: bool = True
    ) -> None:
        self.database_url = database_url
        engine_kwargs: dict[str, Any] = {"future": True, "pool_pre_ping": True}
        if database_url.startswith("sqlite"):
            if database_url.startswith("sqlite:///") and not database_url.endswith(":memory:"):
                db_file = Path(database_url.replace("sqlite:///", "", 1))
                db_file.parent.mkdir(parents=True, exist_ok=True)
            engine_kwargs["connect_args"] = {"check_same_thread": False}
        else:
            engine_kwargs["pool_size"] = 10
            engine_kwargs["max_overflow"] = 20

        self.engine = create_engine(database_url, **engine_kwargs)
        if create_tables:
            Base.metadata.create_all(self.engine)
        self._session_factory = sessionmaker(bind=self.engine, expire_on_commit=False)
        self._advice_cache: dict[tuple[str, str, int], dict[str, Any]] = {}
        self._latest_price_date: Optional[str] = None

    def session(self) -> Session:
        return self._session_factory()

    @contextmanager
    def transaction(self) -> Iterator[Session]:
        """Provide an atomic transaction scope with automatic rollback on error."""
        sess = self._session_factory()
        try:
            yield sess
            sess.commit()
        except Exception:
            sess.rollback()
            raise
        finally:
            sess.close()

    def check_health(self) -> dict[str, Any]:
        """Verify database connectivity and report row counts."""
        try:
            with self.session() as sess:
                sess.execute(text("SELECT 1"))
                crops_count = sess.query(func.count(CropORM.id)).scalar() or 0
                markets_count = sess.query(func.count(MarketORM.id)).scalar() or 0
                prices_count = sess.query(func.count(HistoricalPriceORM.id)).scalar() or 0
                forecasts_count = sess.query(func.count(ForecastORM.id)).scalar() or 0
            return {
                "status": "ok",
                "dialect": self.engine.dialect.name,
                "counts": {
                    "crops": int(crops_count),
                    "markets": int(markets_count),
                    "historical_prices": int(prices_count),
                    "forecasts": int(forecasts_count),
                },
            }
        except Exception as exc:
            return {"status": "error", "error": str(exc)}

    def set_latest_price_date(self, value: Optional[str]) -> None:
        self._latest_price_date = value

    def latest_price_date(self) -> Optional[str]:
        if self._latest_price_date is not None:
            return self._latest_price_date
        with self.session() as sess:
            max_dt = sess.query(func.max(HistoricalPriceORM.price_date)).scalar()
            return str(max_dt) if max_dt else None

    def put_advice(self, row: dict[str, Any]) -> None:
        key = (str(row["crop"]), str(row["market"]), int(row["horizon"]))
        self._advice_cache[key] = row

    def get_advice(self, crop: str, market: str, horizon: int) -> Optional[dict[str, Any]]:
        return self._advice_cache.get((crop, market, horizon))

    # --- Consent ---
    def save_consent(
        self,
        user_id: str,
        consented: bool,
        lang: str = "gu",
        consent_type: str = "data_and_alerts",
    ) -> None:
        with self.transaction() as sess:
            obj = sess.get(UserConsentORM, user_id)
            if obj is None:
                obj = UserConsentORM(user_id=user_id, consented=consented, lang=lang)
                sess.add(obj)
            else:
                obj.consented = consented
                obj.lang = lang
                obj.updated_at = _utcnow()
            sess.add(
                ConsentRecordORM(
                    user_id=user_id,
                    consent_type=consent_type,
                    consented=consented,
                    lang=lang,
                )
            )

    def get_consent(self, user_id: str) -> bool:
        with self.session() as sess:
            obj = sess.get(UserConsentORM, user_id)
            return bool(obj and obj.consented)

    # --- Users & Farmer Profiles ---
    def create_or_update_user(
        self,
        user_id: str,
        display_name: Optional[str] = None,
        phone_or_email: Optional[str] = None,
        password_hash: Optional[str] = None,
        role: str = "farmer",
    ) -> dict[str, Any]:
        with self.transaction() as sess:
            user = sess.query(UserORM).filter(UserORM.user_id == user_id).first()
            if user is None:
                user = UserORM(
                    user_id=user_id,
                    display_name=display_name,
                    phone_or_email=phone_or_email,
                    password_hash=password_hash,
                    role=role,
                )
                sess.add(user)
                sess.flush()
            else:
                if display_name is not None:
                    user.display_name = display_name
                if phone_or_email is not None:
                    user.phone_or_email = phone_or_email
                if password_hash is not None:
                    user.password_hash = password_hash
                user.updated_at = _utcnow()
            return {
                "user_id": user.user_id,
                "display_name": user.display_name,
                "phone_or_email": user.phone_or_email,
                "role": user.role,
                "is_active": user.is_active,
            }

    def get_user(self, user_id: str) -> Optional[dict[str, Any]]:
        with self.session() as sess:
            user = sess.query(UserORM).filter(UserORM.user_id == user_id).first()
            if user is None:
                return None
            return {
                "user_id": user.user_id,
                "display_name": user.display_name,
                "phone_or_email": user.phone_or_email,
                "password_hash": user.password_hash,
                "role": user.role,
                "is_active": user.is_active,
            }

    def get_user_by_identifier(self, identifier: str) -> Optional[dict[str, Any]]:
        with self.session() as sess:
            user = (
                sess.query(UserORM)
                .filter((UserORM.user_id == identifier) | (UserORM.phone_or_email == identifier))
                .first()
            )
            if user is None:
                return None
            return {
                "user_id": user.user_id,
                "display_name": user.display_name,
                "phone_or_email": user.phone_or_email,
                "password_hash": user.password_hash,
                "role": user.role,
                "is_active": user.is_active,
            }

    def save_farmer_profile(
        self,
        user_id: str,
        preferred_language: str = "gu",
        district: Optional[str] = None,
        preferred_markets: Optional[list[str]] = None,
        crops_grown: Optional[list[str]] = None,
        onboarding_completed: bool = True,
        vehicle_type: Optional[str] = None,
        storage_available: Optional[bool] = None,
        storage_capacity_quintals: Optional[float] = None,
        storage_cost_per_quintal_per_week: Optional[float] = None,
    ) -> dict[str, Any]:
        with self.transaction() as sess:
            user = sess.query(UserORM).filter(UserORM.user_id == user_id).first()
            if user is None:
                sess.add(UserORM(user_id=user_id, role="farmer"))
                sess.flush()

            prof = sess.query(FarmerProfileORM).filter(FarmerProfileORM.user_id == user_id).first()
            markets_list = preferred_markets if preferred_markets is not None else []
            crops_list = crops_grown if crops_grown is not None else []
            if prof is None:
                prof = FarmerProfileORM(
                    user_id=user_id,
                    preferred_language=preferred_language,
                    district=district,
                    preferred_markets_json=json.dumps(markets_list),
                    crops_grown_json=json.dumps(crops_list),
                    onboarding_completed=onboarding_completed,
                )
                sess.add(prof)
            else:
                prof.preferred_language = preferred_language
                if district is not None:
                    prof.district = district
                if preferred_markets is not None:
                    prof.preferred_markets_json = json.dumps(preferred_markets)
                if crops_grown is not None:
                    prof.crops_grown_json = json.dumps(crops_grown)
                prof.onboarding_completed = onboarding_completed
                prof.updated_at = _utcnow()

            pref = (
                sess.query(FarmerPreferenceORM)
                .filter(FarmerPreferenceORM.user_id == user_id)
                .first()
            )
            pref_crop = crops_list[0] if crops_list else (pref.preferred_crop if pref else None)
            pref_mkt = (
                markets_list[0] if markets_list else (pref.preferred_market if pref else None)
            )
            if pref is None:
                pref = FarmerPreferenceORM(
                    user_id=user_id,
                    preferred_crop=pref_crop,
                    preferred_market=pref_mkt,
                    lang=preferred_language,
                    vehicle_type=vehicle_type,
                )
                sess.add(pref)
            else:
                if pref_crop is not None:
                    pref.preferred_crop = pref_crop
                if pref_mkt is not None:
                    pref.preferred_market = pref_mkt
                pref.lang = preferred_language
                if vehicle_type is not None:
                    pref.vehicle_type = vehicle_type
                pref.updated_at = _utcnow()

            if storage_available is not None:
                stor = (
                    sess.query(FarmerStorageInfoORM)
                    .filter(FarmerStorageInfoORM.user_id == user_id)
                    .first()
                )
                if stor is None:
                    stor = FarmerStorageInfoORM(
                        user_id=user_id,
                        storage_available=storage_available,
                        storage_capacity_quintals=storage_capacity_quintals,
                        storage_cost_per_quintal_per_week=storage_cost_per_quintal_per_week,
                    )
                    sess.add(stor)
                else:
                    stor.storage_available = storage_available
                    if storage_capacity_quintals is not None:
                        stor.storage_capacity_quintals = storage_capacity_quintals
                    if storage_cost_per_quintal_per_week is not None:
                        stor.storage_cost_per_quintal_per_week = storage_cost_per_quintal_per_week
                    stor.updated_at = _utcnow()

            sess.flush()
            return self._serialize_profile(prof, pref, None)

    def _serialize_profile(
        self,
        prof: FarmerProfileORM,
        pref: Optional[FarmerPreferenceORM],
        stor: Optional[FarmerStorageInfoORM],
    ) -> dict[str, Any]:
        return {
            "user_id": prof.user_id,
            "preferred_language": prof.preferred_language,
            "district": prof.district,
            "preferred_markets": json.loads(prof.preferred_markets_json or "[]"),
            "crops_grown": json.loads(prof.crops_grown_json or "[]"),
            "onboarding_completed": prof.onboarding_completed,
            "vehicle_type": pref.vehicle_type if pref else None,
            "storage_available": stor.storage_available if stor else None,
            "storage_capacity_quintals": stor.storage_capacity_quintals if stor else None,
            "storage_cost_per_quintal_per_week": (
                stor.storage_cost_per_quintal_per_week if stor else None
            ),
            "updated_at": prof.updated_at.isoformat() if prof.updated_at else None,
        }

    def get_farmer_profile(self, user_id: str) -> Optional[dict[str, Any]]:
        with self.session() as sess:
            prof = sess.query(FarmerProfileORM).filter(FarmerProfileORM.user_id == user_id).first()
            if prof is None:
                return None
            pref = (
                sess.query(FarmerPreferenceORM)
                .filter(FarmerPreferenceORM.user_id == user_id)
                .first()
            )
            stor = (
                sess.query(FarmerStorageInfoORM)
                .filter(FarmerStorageInfoORM.user_id == user_id)
                .first()
            )
            out = self._serialize_profile(prof, pref, stor)
            user = sess.query(UserORM).filter(UserORM.user_id == user_id).first()
            if user:
                out["display_name"] = user.display_name
                out["role"] = user.role
            out["consented"] = self.get_consent(user_id)
            return out

    # --- Reference Data & Historical Prices Seeding/Queries ---
    def sync_reference_data(self, cfg: dict[str, Any]) -> dict[str, int]:
        """Idempotently populate crops, markets, and market coordinates from config.yaml."""
        crops_cfg = cfg.get("crops", [])
        intel_crops = cfg.get("intelligence", {}).get("crops", {})
        region_cfg = cfg.get("region", {})
        default_state = str(region_cfg.get("state", "Gujarat"))
        markets_cfg = region_cfg.get("markets", [])

        added_crops = 0
        added_markets = 0
        with self.transaction() as sess:
            for c_item in crops_cfg:
                name_en = str(c_item["name"]).strip()
                slug = name_en.lower().replace(" ", "_")
                c_meta = intel_crops.get(name_en, {})
                loc = CROP_LOCALIZATION.get(name_en, {"gu": name_en, "hi": name_en})
                existing = sess.query(CropORM).filter(CropORM.slug == slug).first()
                if existing is None:
                    sess.add(
                        CropORM(
                            slug=slug,
                            name_en=name_en,
                            name_gu=loc["gu"],
                            name_hi=loc["hi"],
                            perishability=str(c_meta.get("perishability", "medium")),
                            spoilage_rate_per_week=float(
                                c_meta.get("spoilage_rate_per_week", 0.015)
                            ),
                            storage_cost_per_quintal_per_week=float(
                                c_meta.get("storage_cost_per_quintal_per_week", 25.0)
                            ),
                            max_safe_holding_days=int(c_meta.get("max_safe_holding_days", 30)),
                        )
                    )
                    added_crops += 1

            for m_item in markets_cfg:
                mkt_id = str(m_item["id"])
                mkt_name = str(m_item["name"]).replace(" APMC", "").strip()
                loc_m = MARKET_LOCALIZATION.get(mkt_id, {})
                existing_m = sess.query(MarketORM).filter(MarketORM.market_id == mkt_id).first()
                if existing_m is None:
                    sess.add(
                        MarketORM(
                            market_id=mkt_id,
                            name=mkt_name,
                            name_gu=loc_m.get("gu", mkt_name),
                            name_hi=loc_m.get("hi", mkt_name),
                            district=str(m_item.get("district", "")),
                            state=str(m_item.get("state", default_state)),
                        )
                    )
                    sess.flush()
                    added_markets += 1
                existing_c = (
                    sess.query(MarketCoordinateORM)
                    .filter(MarketCoordinateORM.market_id == mkt_id)
                    .first()
                )
                if existing_c is None:
                    sess.add(
                        MarketCoordinateORM(
                            market_id=mkt_id,
                            latitude=float(m_item["lat"])
                            if m_item.get("lat") is not None
                            else None,
                            longitude=float(m_item["lon"])
                            if m_item.get("lon") is not None
                            else None,
                            coordinate_source=str(
                                m_item.get("coordinate_source", "open-meteo-geocoding")
                            ),
                            verification_status=str(m_item.get("verification_status", "verified")),
                        )
                    )
        return {"added_crops": added_crops, "added_markets": added_markets}

    def sync_master_dataframe(
        self, master_df: pd.DataFrame, limit_if_populated: bool = True
    ) -> int:
        """Persist master_dataset observations into historical_prices and weather_observations."""
        if master_df.empty:
            return 0
        with self.session() as sess:
            existing_count = sess.query(func.count(HistoricalPriceORM.id)).scalar() or 0
            if limit_if_populated and existing_count > 0:
                return 0

        work = master_df.copy()
        work["date"] = pd.to_datetime(work["date"], errors="coerce").dt.date
        work = work.dropna(subset=["date", "modal_price", "market_id", "commodity"])

        inserted = 0
        with self.transaction() as sess:
            crop_map = {c.name_en.lower(): c.id for c in sess.query(CropORM).all()}
            var_map = {(v.crop_id, v.name.lower()): v.id for v in sess.query(CropVarietyORM).all()}
            existing_mkts = {m.market_id for m in sess.query(MarketORM).all()}

            for _, row in work.iterrows():
                c_name = str(row["commodity"]).strip()
                c_id = crop_map.get(c_name.lower())
                if c_id is None:
                    loc = CROP_LOCALIZATION.get(c_name, {"gu": c_name, "hi": c_name})
                    new_crop = CropORM(
                        slug=c_name.lower().replace(" ", "_"),
                        name_en=c_name,
                        name_gu=loc["gu"],
                        name_hi=loc["hi"],
                    )
                    sess.add(new_crop)
                    sess.flush()
                    c_id = new_crop.id
                    crop_map[c_name.lower()] = c_id

                mkt_id = str(row["market_id"]).strip()
                if mkt_id not in existing_mkts:
                    sess.add(
                        MarketORM(
                            market_id=mkt_id,
                            name=str(row.get("market", mkt_id)),
                            district=str(row.get("district", "")),
                            state=str(row.get("state", "Gujarat")),
                        )
                    )
                    sess.flush()
                    existing_mkts.add(mkt_id)

                var_name = str(row.get("variety") or "Other").strip()
                var_id = var_map.get((c_id, var_name.lower()))
                if var_id is None:
                    new_var = CropVarietyORM(crop_id=c_id, name=var_name)
                    sess.add(new_var)
                    sess.flush()
                    var_id = new_var.id
                    var_map[(c_id, var_name.lower())] = var_id

                grade = str(row.get("grade") or "FAQ").strip()
                dt_val = row["date"]
                exists = (
                    sess.query(HistoricalPriceORM.id)
                    .filter(
                        HistoricalPriceORM.price_date == dt_val,
                        HistoricalPriceORM.market_id == mkt_id,
                        HistoricalPriceORM.crop_id == c_id,
                        HistoricalPriceORM.variety_name == var_name,
                        HistoricalPriceORM.grade == grade,
                    )
                    .first()
                )
                if exists is None:
                    sess.add(
                        HistoricalPriceORM(
                            price_date=dt_val,
                            market_id=mkt_id,
                            crop_id=c_id,
                            variety_id=var_id,
                            variety_name=var_name,
                            grade=grade,
                            min_price=(
                                float(row["min_price"]) if pd.notna(row.get("min_price")) else None
                            ),
                            max_price=(
                                float(row["max_price"]) if pd.notna(row.get("max_price")) else None
                            ),
                            modal_price=float(row["modal_price"]),
                            arrivals=(
                                float(row["arrivals"]) if pd.notna(row.get("arrivals")) else None
                            ),
                            unit=str(row.get("unit") or "Rs./Quintal"),
                            data_quality_flag=str(row.get("data_quality_flag") or "ok"),
                            price_source=str(row.get("price_source") or "huggingface_mandi"),
                        )
                    )
                    inserted += 1

            # Weather observations deduplicated by (obs_date, market_id)
            if {"rain_mm", "temperature_max", "temperature_min"}.issubset(work.columns):
                w_sub = work.dropna(subset=["rain_mm"]).drop_duplicates(
                    subset=["date", "market_id"]
                )
                for _, w_row in w_sub.iterrows():
                    w_exists = (
                        sess.query(WeatherObservationORM.id)
                        .filter(
                            WeatherObservationORM.obs_date == w_row["date"],
                            WeatherObservationORM.market_id == str(w_row["market_id"]),
                        )
                        .first()
                    )
                    if w_exists is None:
                        tmax = (
                            float(w_row["temperature_max"])
                            if pd.notna(w_row.get("temperature_max"))
                            else None
                        )
                        tmin = (
                            float(w_row["temperature_min"])
                            if pd.notna(w_row.get("temperature_min"))
                            else None
                        )
                        tmean = (
                            (tmax + tmin) / 2.0 if (tmax is not None and tmin is not None) else None
                        )
                        sess.add(
                            WeatherObservationORM(
                                obs_date=w_row["date"],
                                market_id=str(w_row["market_id"]),
                                rain_mm=float(w_row["rain_mm"]),
                                temperature_max=tmax,
                                temperature_min=tmin,
                                temperature_mean=tmean,
                                weather_source=str(
                                    w_row.get("weather_source") or "open_meteo_archive"
                                ),
                            )
                        )
        return inserted

    def sync_model_registry(self, registry_payload: dict[str, Any]) -> int:
        """Persist model registry entries into model_versions table."""
        entries = registry_payload.get("entries", [])
        data_ver = str(registry_payload.get("data_version", "unknown"))
        added = 0
        with self.transaction() as sess:
            for entry in entries:
                mkt_id = str(entry["market_id"])
                crop = str(entry["commodity"])
                horizon = int(entry["horizon"])
                version_tag = f"lgbm_{mkt_id}_{crop.lower()}_h{horizon}_{data_ver}"
                existing = (
                    sess.query(ModelVersionORM)
                    .filter(ModelVersionORM.version_tag == version_tag)
                    .first()
                )
                if existing is None:
                    sess.add(
                        ModelVersionORM(
                            version_tag=version_tag,
                            crop=crop,
                            market_id=mkt_id,
                            horizon_days=horizon,
                            model_type="+".join(entry.get("ensemble_components", ["lightgbm"])),
                            artifact_path=str(entry.get("artifact_path", "")),
                            data_version=str(entry.get("data_version", data_ver)),
                            is_production=True,
                            metrics_json=json.dumps(entry),
                        )
                    )
                    added += 1
        return added

    def list_crops(self) -> list[dict[str, Any]]:
        with self.session() as sess:
            crops = sess.query(CropORM).order_by(CropORM.name_en.asc()).all()
            out: list[dict[str, Any]] = []
            for c in crops:
                varieties = (
                    sess.query(CropVarietyORM.name)
                    .filter(CropVarietyORM.crop_id == c.id)
                    .order_by(CropVarietyORM.name.asc())
                    .all()
                )
                out.append(
                    {
                        "id": c.slug,
                        "numeric_id": c.id,
                        "name_en": c.name_en,
                        "name_gu": c.name_gu,
                        "name_hi": c.name_hi,
                        "perishability": c.perishability,
                        "spoilage_rate_per_week": c.spoilage_rate_per_week,
                        "storage_cost_per_quintal_per_week": c.storage_cost_per_quintal_per_week,
                        "max_safe_holding_days": c.max_safe_holding_days,
                        "varieties": [v[0] for v in varieties],
                    }
                )
            return out

    def get_crop(self, crop_id: str) -> Optional[dict[str, Any]]:
        key = crop_id.strip().lower()
        for c in self.list_crops():
            if c["id"] == key or c["name_en"].lower() == key or str(c["numeric_id"]) == key:
                return c
        return None

    def list_markets(self, district: Optional[str] = None) -> list[dict[str, Any]]:
        with self.session() as sess:
            q = sess.query(MarketORM, MarketCoordinateORM).outerjoin(
                MarketCoordinateORM, MarketORM.market_id == MarketCoordinateORM.market_id
            )
            if district:
                q = q.filter(func.lower(MarketORM.district) == district.strip().lower())
            rows = q.order_by(MarketORM.name.asc()).all()
            return [
                {
                    "market_id": m.market_id,
                    "name": m.name,
                    "name_gu": m.name_gu or m.name,
                    "name_hi": m.name_hi or m.name,
                    "district": m.district,
                    "state": m.state,
                    "latitude": coord.latitude if coord else None,
                    "longitude": coord.longitude if coord else None,
                    "coordinate_source": coord.coordinate_source if coord else "unverified",
                    "verification_status": coord.verification_status if coord else "unresolved",
                }
                for m, coord in rows
            ]

    def get_market(self, market_id: str) -> Optional[dict[str, Any]]:
        key = market_id.strip().lower()
        with self.session() as sess:
            row = (
                sess.query(MarketORM, MarketCoordinateORM, MarketMasterMetaORM)
                .outerjoin(MarketCoordinateORM, MarketORM.market_id == MarketCoordinateORM.market_id)
                .outerjoin(MarketMasterMetaORM, MarketORM.market_id == MarketMasterMetaORM.market_id)
                .filter(
                    (func.lower(MarketORM.market_id) == key)
                    | (func.lower(MarketORM.name) == key)
                )
                .first()
            )
            if row is None:
                return None
            m, coord, meta = row
            return {
                "market_id": m.market_id,
                "name": m.name,
                "original_name": meta.original_market_name if meta else m.name,
                "name_gu": m.name_gu or m.name,
                "name_hi": m.name_hi or m.name,
                "district": m.district,
                "state": m.state,
                "state_id": meta.state_lgd_code if meta else None,
                "state_lgd_code": meta.state_lgd_code if meta else None,
                "district_id": meta.district_lgd_code if meta else None,
                "district_lgd_code": meta.district_lgd_code if meta else None,
                "latitude": coord.latitude if coord else None,
                "longitude": coord.longitude if coord else None,
                "coordinate_source": coord.coordinate_source if coord else "unverified",
                "verification_status": coord.verification_status if coord else "unverified",
                "review_status": meta.review_status if meta else "unverified",
                "commodity_count": meta.commodity_count if meta else 0,
                "reporting_dates": meta.reporting_dates if meta else 0,
                "record_count": meta.record_count if meta else 0,
                "first_date": meta.first_date if meta else None,
                "last_date": meta.last_date if meta else None,
                "aliases": json.loads(meta.aliases_json) if meta and meta.aliases_json else [],
            }

    # --- Forecasts & Risk Analyses ---
    def get_cached_forecast(
        self, crop: str, market_id: str, horizon_days: int, data_date: str, model_version: str
    ) -> Optional[dict[str, Any]]:
        with self.session() as sess:
            row = (
                sess.query(ForecastORM)
                .filter(
                    func.lower(ForecastORM.crop) == crop.lower(),
                    ForecastORM.market_id == market_id,
                    ForecastORM.horizon_days == horizon_days,
                    ForecastORM.data_date == data_date,
                    ForecastORM.model_version == model_version,
                )
                .first()
            )
            if row is None or not row.payload_json or row.payload_json == "{}":
                return None
            return json.loads(row.payload_json)

    def save_forecast(
        self, risk_dict: dict[str, Any], market_id: str, dataset_version: Optional[str] = None
    ) -> int:
        with self.transaction() as sess:
            existing = (
                sess.query(ForecastORM)
                .filter(
                    ForecastORM.crop == risk_dict["crop"],
                    ForecastORM.market_id == market_id,
                    ForecastORM.horizon_days == int(risk_dict["forecast_horizon_days"]),
                    ForecastORM.data_date == risk_dict["data_date"],
                    ForecastORM.model_version == risk_dict["model_version"],
                )
                .first()
            )
            if existing is not None:
                return int(existing.id)
            crop_obj = (
                sess.query(CropORM)
                .filter(func.lower(CropORM.name_en) == risk_dict["crop"].lower())
                .first()
            )
            mv_obj = (
                sess.query(ModelVersionORM)
                .filter(
                    func.lower(ModelVersionORM.crop) == risk_dict["crop"].lower(),
                    ModelVersionORM.market_id == market_id,
                    ModelVersionORM.horizon_days == int(risk_dict["forecast_horizon_days"]),
                    ModelVersionORM.is_production.is_(True),
                )
                .order_by(ModelVersionORM.id.desc())
                .first()
            )
            row = ForecastORM(
                crop_id=crop_obj.id if crop_obj else None,
                crop=risk_dict["crop"],
                market_id=market_id,
                market_name=risk_dict["market"],
                horizon_days=int(risk_dict["forecast_horizon_days"]),
                data_date=risk_dict["data_date"],
                current_price=float(risk_dict["current_price"]),
                predicted_price=float(risk_dict["predicted_price"]),
                lower_bound=float(risk_dict["lower_prediction_bound"]),
                upper_bound=float(risk_dict["upper_prediction_bound"]),
                expected_change_pct=float(risk_dict["expected_change_pct"]),
                interval_width_pct=float(risk_dict["interval_width_pct"]),
                nominal_coverage=float(risk_dict["nominal_coverage"]),
                empirical_coverage=risk_dict.get("empirical_coverage"),
                historical_error_json=json.dumps(risk_dict.get("historical_model_error", {})),
                reliability=risk_dict["reliability"],
                risk_level=risk_dict["risk_level"],
                is_stale=bool(risk_dict["is_stale"]),
                days_since_update=int(risk_dict.get("days_since_update", 0)),
                model_version=risk_dict["model_version"],
                model_version_id=mv_obj.id if mv_obj else None,
                dataset_version=dataset_version,
                payload_json=json.dumps(risk_dict),
            )
            sess.add(row)
            sess.flush()
            return int(row.id)

    def get_forecast_history(
        self,
        crop: Optional[str] = None,
        market: Optional[str] = None,
        horizon_days: Optional[int] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        with self.session() as sess:
            q = sess.query(ForecastORM)
            if crop:
                q = q.filter(func.lower(ForecastORM.crop) == crop.strip().lower())
            if market:
                m_cf = market.strip().lower()
                q = q.filter(
                    (func.lower(ForecastORM.market_id) == m_cf)
                    | (func.lower(ForecastORM.market_name) == m_cf)
                )
            if horizon_days is not None:
                q = q.filter(ForecastORM.horizon_days == horizon_days)
            total = q.count()
            rows = (
                q.order_by(ForecastORM.data_date.desc(), ForecastORM.id.desc())
                .offset(offset)
                .limit(limit)
                .all()
            )
            items = []
            for r in rows:
                item = json.loads(r.payload_json) if r.payload_json else {}
                item["forecast_id"] = r.id
                item["dataset_version"] = r.dataset_version
                item["created_at"] = r.created_at.isoformat() if r.created_at else None
                items.append(item)
            return items, int(total)

    def save_risk_analysis(
        self, risk_dict: dict[str, Any], dataset_version: Optional[str] = None
    ) -> int:
        with self.transaction() as sess:
            row = RiskAnalysisORM(
                crop=risk_dict["crop"],
                market=risk_dict["market"],
                forecast_horizon_days=int(risk_dict["forecast_horizon_days"]),
                data_date=risk_dict["data_date"],
                current_price=float(risk_dict["current_price"]),
                predicted_price=float(risk_dict["predicted_price"]),
                lower_bound=float(risk_dict["lower_prediction_bound"]),
                upper_bound=float(risk_dict["upper_prediction_bound"]),
                nominal_coverage=float(risk_dict["nominal_coverage"]),
                empirical_coverage=risk_dict.get("empirical_coverage"),
                historical_error_json=json.dumps(risk_dict.get("historical_model_error", {})),
                reliability=risk_dict["reliability"],
                risk_level=risk_dict["risk_level"],
                is_stale=bool(risk_dict["is_stale"]),
                model_version=risk_dict["model_version"],
                dataset_version=dataset_version,
            )
            sess.add(row)
            sess.flush()
            return int(row.id)

    def save_mandi_comparison(self, comp_dict: dict[str, Any]) -> int:
        with self.transaction() as sess:
            row = MandiComparisonORM(
                crop=comp_dict["crop"],
                variety=comp_dict.get("variety"),
                as_of_date=comp_dict["as_of_date"],
                quantity_quintals=float(comp_dict["quantity_quintals"]),
                vehicle_type=comp_dict["vehicle_type"],
                best_market=comp_dict.get("best_market"),
                best_net_value=comp_dict.get("best_net_value"),
                results_json=json.dumps(comp_dict.get("comparisons", [])),
            )
            sess.add(row)
            sess.flush()
            return int(row.id)

    def save_anomalies(self, anomalies: list[dict[str, Any]]) -> int:
        saved = 0
        with self.transaction() as sess:
            for a in anomalies:
                exists = (
                    sess.query(PriceAnomalyORM.id)
                    .filter(
                        PriceAnomalyORM.market == a["market"],
                        PriceAnomalyORM.crop == a["crop"],
                        PriceAnomalyORM.detection_date == a["detection_date"],
                        PriceAnomalyORM.anomaly_type == a["anomaly_type"],
                    )
                    .first()
                )
                if exists is None:
                    rng = a.get("expected_price_range", {})
                    sess.add(
                        PriceAnomalyORM(
                            market=a["market"],
                            crop=a["crop"],
                            detection_date=a["detection_date"],
                            observed_price=float(a["observed_price"]),
                            expected_low=float(rng.get("low", 0.0)),
                            expected_high=float(rng.get("high", 0.0)),
                            deviation_percentage=float(a["deviation_percentage"]),
                            anomaly_type=a["anomaly_type"],
                            detection_method=a["detection_method"],
                            severity=a["severity"],
                            classification=a["classification"],
                            investigation_status=a["investigation_status"],
                            explanation=a["explanation"],
                        )
                    )
                    saved += 1
        return saved

    def save_recommendation(
        self,
        user_id: str,
        decision_dict: dict[str, Any],
        risk_analysis_id: Optional[int] = None,
        explanation_dict: Optional[dict[str, Any]] = None,
        forecast_id: Optional[int] = None,
    ) -> int:
        with self.transaction() as sess:
            rec = RecommendationORM(
                user_id_hash=hash_user_id(user_id),
                risk_analysis_id=risk_analysis_id,
                forecast_id=forecast_id,
                crop=decision_dict["crop"],
                current_market=decision_dict["current_market"],
                horizon_days=int(decision_dict["horizon_days"]),
                recommendation=decision_dict["recommendation"],
                current_net_value=decision_dict.get("current_estimated_net_value"),
                expected_future_net_value=decision_dict.get("expected_future_net_value"),
                estimated_incremental_value=decision_dict.get("estimated_incremental_value"),
                risk_level=decision_dict["risk_level"],
                forecast_reliability=decision_dict["forecast_reliability"],
                model_version=decision_dict.get("model_version"),
                dataset_version=decision_dict.get("dataset_version"),
                payload_json=json.dumps(decision_dict),
            )
            sess.add(rec)
            sess.flush()

            if explanation_dict is not None:
                exp = RecommendationExplanationORM(
                    recommendation_id=rec.id,
                    model_version=str(
                        explanation_dict.get("model_version")
                        or decision_dict.get("model_version")
                        or "unknown"
                    ),
                    farmer_summary_en=str(explanation_dict.get("farmer_summary_en", "")),
                    farmer_summary_gu=str(explanation_dict.get("farmer_summary_gu", "")),
                    drivers_json=json.dumps(explanation_dict.get("forecast_drivers") or {}),
                )
                sess.add(exp)

            return int(rec.id)

    def get_recommendation_history(
        self,
        user_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        u_hash = hash_user_id(user_id)
        with self.session() as sess:
            rows = (
                sess.query(RecommendationORM)
                .filter(RecommendationORM.user_id_hash == u_hash)
                .order_by(RecommendationORM.id.desc())
                .offset(offset)
                .limit(limit)
                .all()
            )
            results: list[dict[str, Any]] = []
            for r in rows:
                payload = json.loads(r.payload_json)
                payload["record_id"] = r.id
                payload["created_at"] = r.created_at.isoformat()
                results.append(payload)
            return results

    # --- Alerts & Notifications ---
    def save_alert_subscription(self, prefs_dict: dict[str, Any]) -> None:
        with self.transaction() as sess:
            uid = prefs_dict["user_id"]
            obj = sess.query(AlertSubscriptionORM).filter_by(user_id=uid).first()
            if obj is None:
                obj = AlertSubscriptionORM(
                    user_id=uid,
                    crop=prefs_dict["crop"],
                    market=prefs_dict["market"],
                    lang=prefs_dict.get("lang", "gu"),
                    channel=prefs_dict.get("channel", "telegram"),
                    channel_target=prefs_dict.get("channel_target"),
                    consent_given=bool(prefs_dict.get("consent_given", False)),
                    enabled=bool(prefs_dict.get("enabled", True)),
                    preferences_json=json.dumps(prefs_dict),
                )
                sess.add(obj)
            else:
                obj.crop = prefs_dict["crop"]
                obj.market = prefs_dict["market"]
                obj.lang = prefs_dict.get("lang", "gu")
                obj.channel = prefs_dict.get("channel", "telegram")
                if "channel_target" in prefs_dict:
                    obj.channel_target = prefs_dict.get("channel_target")
                obj.consent_given = bool(prefs_dict.get("consent_given", False))
                obj.enabled = bool(prefs_dict.get("enabled", True))
                obj.preferences_json = json.dumps(prefs_dict)
                obj.updated_at = _utcnow()

    def get_alert_subscription(self, user_id: str) -> Optional[dict[str, Any]]:
        with self.session() as sess:
            obj = sess.query(AlertSubscriptionORM).filter_by(user_id=user_id).first()
            if obj is None:
                return None
            return json.loads(obj.preferences_json)

    def list_enabled_alert_subscriptions(self) -> list[dict[str, Any]]:
        with self.session() as sess:
            rows = (
                sess.query(AlertSubscriptionORM)
                .filter(
                    AlertSubscriptionORM.enabled.is_(True),
                    AlertSubscriptionORM.consent_given.is_(True),
                )
                .all()
            )
            return [json.loads(r.preferences_json) for r in rows]

    def was_notification_recently_sent(
        self, user_id: str, dedup_key: str, cooldown_hours: int
    ) -> bool:
        u_hash = hash_user_id(user_id)
        with self.session() as sess:
            row = (
                sess.query(NotificationHistoryORM)
                .filter(
                    NotificationHistoryORM.user_id_hash == u_hash,
                    NotificationHistoryORM.dedup_key == dedup_key,
                    NotificationHistoryORM.delivery_status == "sent",
                )
                .order_by(NotificationHistoryORM.id.desc())
                .first()
            )
            if row is None or row.created_at is None:
                return False
            created = (
                row.created_at
                if row.created_at.tzinfo is not None
                else row.created_at.replace(tzinfo=timezone.utc)
            )
            elapsed_hours = (_utcnow() - created).total_seconds() / 3600.0
            return elapsed_hours < cooldown_hours

    def save_notification_history(
        self, alert_dict: dict[str, Any], lang: str = "gu", channel: str = "telegram"
    ) -> None:
        with self.transaction() as sess:
            msg = (
                alert_dict.get("message_gu") if lang == "gu" else alert_dict.get("message_en")
            ) or ""
            rec = NotificationHistoryORM(
                alert_id=alert_dict["alert_id"],
                user_id_hash=hash_user_id(alert_dict["user_id"]),
                alert_type=alert_dict["alert_type"],
                crop=alert_dict["crop"],
                market=alert_dict["market"],
                channel=channel,
                severity=alert_dict.get("severity", "medium"),
                dedup_key=alert_dict["dedup_key"],
                delivery_status=alert_dict["delivery_status"],
                delivery_error=alert_dict.get("delivery_error"),
                message_text=msg,
            )
            sess.add(rec)

    def get_notification_history(
        self,
        user_id: str,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        u_hash = hash_user_id(user_id)
        with self.session() as sess:
            q = sess.query(NotificationHistoryORM).filter(
                NotificationHistoryORM.user_id_hash == u_hash
            )
            total = q.count()
            rows = q.order_by(NotificationHistoryORM.id.desc()).offset(offset).limit(limit).all()
            items = [
                {
                    "id": r.id,
                    "alert_id": r.alert_id,
                    "alert_type": r.alert_type,
                    "crop": r.crop,
                    "market": r.market,
                    "channel": r.channel,
                    "severity": r.severity,
                    "delivery_status": r.delivery_status,
                    "delivery_error": r.delivery_error,
                    "message_text": r.message_text,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
            return items, int(total)

    # --- Pipeline Execution Tracking ---
    def record_pipeline_run(
        self,
        pipeline_name: str,
        stage: str,
        status: str,
        records_processed: int = 0,
        dataset_version: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
        started_at: Optional[datetime] = None,
        finished_at: Optional[datetime] = None,
    ) -> int:
        with self.transaction() as sess:
            row = PipelineRunORM(
                pipeline_name=pipeline_name,
                stage=stage,
                status=status,
                records_processed=records_processed,
                dataset_version=dataset_version,
                details_json=json.dumps(details or {}),
                started_at=started_at or _utcnow(),
                finished_at=finished_at or _utcnow(),
            )
            sess.add(row)
            sess.flush()
            return int(row.id)

    def get_latest_pipeline_runs(self, limit: int = 10) -> list[dict[str, Any]]:
        with self.session() as sess:
            rows = sess.query(PipelineRunORM).order_by(PipelineRunORM.id.desc()).limit(limit).all()
            return [
                {
                    "id": r.id,
                    "pipeline_name": r.pipeline_name,
                    "stage": r.stage,
                    "status": r.status,
                    "records_processed": r.records_processed,
                    "dataset_version": r.dataset_version,
                    "details": json.loads(r.details_json or "{}"),
                    "started_at": r.started_at.isoformat() if r.started_at else None,
                    "finished_at": r.finished_at.isoformat() if r.finished_at else None,
                }
                for r in rows
            ]

    # --- Nationwide Master Sync & Queries ---
    def sync_nationwide_masters(
        self,
        ref_dir: Path = Path("data/reference"),
        reports_dir: Path = Path("data/reports"),
    ) -> dict[str, int]:
        """Idempotently sync complete nationwide masters into the SQL database."""
        counts: dict[str, int] = {}

        with self.transaction() as sess:
            # 1. Geo States (all 36 LGD States & UTs)
            states_csv = ref_dir / "lgd_states.csv"
            if states_csv.exists():
                sdf = pd.read_csv(states_csv, dtype={"lgd_code": str})
                sess.query(GeoStateORM).delete()
                for _, r in sdf.iterrows():
                    sess.add(
                        GeoStateORM(
                            lgd_code=str(r["lgd_code"]).zfill(2),
                            name=str(r["name"]),
                            state_type=str(r["type"]),
                            iso_code=str(r["iso_code"]) if pd.notna(r["iso_code"]) else None,
                            kaggle_aliases_json=str(r.get("kaggle_aliases") or "[]"),
                            has_price_data=bool(r["has_price_data"]),
                            district_count=int(r["district_count"]),
                            price_district_count=int(r["price_district_count"]),
                            market_count=int(r["market_count"]),
                            commodity_count=int(r["commodity_count"]),
                            record_count=int(r["record_count"]),
                            first_date=str(r["first_date"]) if pd.notna(r["first_date"]) else None,
                            last_date=str(r["last_date"]) if pd.notna(r["last_date"]) else None,
                        )
                    )
                counts["geo_states"] = len(sdf)

            # 2. Geo Districts
            dist_csv = ref_dir / "lgd_districts.csv"
            if dist_csv.exists():
                ddf = pd.read_csv(dist_csv, dtype={"state_lgd_code": str, "district_lgd_code": str})
                sess.query(GeoDistrictORM).delete()
                for _, r in ddf.iterrows():
                    sess.add(
                        GeoDistrictORM(
                            district_lgd_code=str(r["district_lgd_code"]),
                            state_name=str(r["state_name"]),
                            state_lgd_code=(
                                str(r["state_lgd_code"]).zfill(2)
                                if pd.notna(r["state_lgd_code"])
                                else None
                            ),
                            district_name=str(r["district_name"]),
                            kaggle_district_names_json=str(r.get("kaggle_district_names") or "[]"),
                            has_price_data=bool(r["has_price_data"]),
                            record_count=int(r["record_count"]),
                            market_count=int(r["market_count"]),
                            commodity_count=int(r["commodity_count"]),
                            first_date=str(r["first_date"]) if pd.notna(r["first_date"]) else None,
                            last_date=str(r["last_date"]) if pd.notna(r["last_date"]) else None,
                        )
                    )
                counts["geo_districts"] = len(ddf)

            # 3. Commodity Master & Crops table
            cmdt_csv = ref_dir / "commodity_master.csv"
            if cmdt_csv.exists():
                cdf = pd.read_csv(cmdt_csv)
                sess.query(CommodityMasterORM).delete()
                existing_crops = {
                    c.name_en.casefold(): c for c in sess.query(CropORM).all()
                }
                existing_slugs = {c.slug for c in existing_crops.values()}
                seen_names = set(existing_crops.keys())

                for _, r in cdf.iterrows():
                    slug = str(r["id"])
                    canonical = str(r["canonical_name"])
                    orig = str(r["original_name"])
                    sess.add(
                        CommodityMasterORM(
                            slug=slug,
                            original_name=orig,
                            canonical_name=canonical,
                            source_commodity_code=(
                                int(r["source_commodity_code"])
                                if pd.notna(r["source_commodity_code"])
                                else None
                            ),
                            category=str(r["category"]),
                            alias_names_json=str(r.get("alias_names") or "[]"),
                            varieties_json=str(r.get("varieties") or "[]"),
                            grades_json=str(r.get("grades") or "[]"),
                            total_records=int(r["total_records"]),
                            valid_records=int(r["valid_records"]),
                            invalid_records=int(r["invalid_records"]),
                            suspicious_records=int(r["suspicious_records"]),
                            first_date=str(r["first_date"]) if pd.notna(r["first_date"]) else None,
                            last_date=str(r["last_date"]) if pd.notna(r["last_date"]) else None,
                            distinct_dates=int(r["distinct_dates"]),
                            state_count=int(r["state_count"]),
                            district_count=int(r["district_count"]),
                            market_count=int(r["market_count"]),
                            available_states_json=str(r.get("available_states") or "[]"),
                            data_quality_status=str(r["data_quality_status"]),
                            forecast_eligible=bool(r["forecast_eligible"]),
                            forecast_eligibility_reason=str(r.get("forecast_eligibility_reason") or ""),
                            is_pilot_crop=bool(r["is_pilot_crop"]),
                        )
                    )
                    # Also ensure CropORM contains all unique commodities for foreign keys/UI
                    if orig.casefold() not in seen_names and slug not in existing_slugs:
                        seen_names.add(orig.casefold())
                        existing_slugs.add(slug)
                        loc = CROP_LOCALIZATION.get(canonical, {"gu": orig, "hi": orig})
                        sess.add(
                            CropORM(
                                slug=slug[:64],
                                name_en=orig[:64],
                                name_gu=loc["gu"][:64],
                                name_hi=loc["hi"][:64],
                                perishability="medium",
                                spoilage_rate_per_week=0.015,
                                storage_cost_per_quintal_per_week=25.0,
                                max_safe_holding_days=30,
                            )
                        )
                counts["commodities"] = len(cdf)

            # 4. Market Master & Markets table
            mkt_csv = ref_dir / "market_master.csv"
            alias_csv = ref_dir / "market_aliases.csv"
            alias_map: dict[str, list[str]] = {}
            if alias_csv.exists():
                adf = pd.read_csv(alias_csv)
                for mid, grp in adf.groupby("market_id"):
                    alias_map[str(mid)] = sorted(
                        {str(x) for x in grp["original_market_name"].dropna().unique()}
                    )

            if mkt_csv.exists():
                mdf = pd.read_csv(mkt_csv, dtype={"state_lgd_code": str, "district_lgd_code": str})
                sess.query(MarketMasterMetaORM).delete()
                existing_mkts = {m.market_id: m for m in sess.query(MarketORM).all()}
                existing_coords = {
                    c.market_id: c for c in sess.query(MarketCoordinateORM).all()
                }
                for _, r in mdf.iterrows():
                    mid = str(r["market_id"])
                    name = str(r["canonical_market_name"])
                    st = str(r["state"])
                    dist = str(r["district"])
                    if mid not in existing_mkts:
                        loc = MARKET_LOCALIZATION.get(mid, {})
                        sess.add(
                            MarketORM(
                                market_id=mid,
                                name=name[:128],
                                name_gu=loc.get("gu", name)[:128],
                                name_hi=loc.get("hi", name)[:128],
                                district=dist[:64],
                                state=st[:64],
                            )
                        )
                    if mid not in existing_coords:
                        lat = float(r["latitude"]) if pd.notna(r["latitude"]) else None
                        lon = float(r["longitude"]) if pd.notna(r["longitude"]) else None
                        sess.add(
                            MarketCoordinateORM(
                                market_id=mid,
                                latitude=lat,
                                longitude=lon,
                                coordinate_source=str(r["coordinate_source"])[:64],
                                verification_status=str(r["verification_status"])[:32],
                            )
                        )
                    sess.add(
                        MarketMasterMetaORM(
                            market_id=mid,
                            original_market_name=str(r["original_market_name"])[:128],
                            state_lgd_code=(
                                str(r["state_lgd_code"]).zfill(2)
                                if pd.notna(r["state_lgd_code"])
                                else None
                            ),
                            district_lgd_code=(
                                str(r["district_lgd_code"])
                                if pd.notna(r["district_lgd_code"])
                                else None
                            ),
                            aliases_json=json.dumps(alias_map.get(mid, [str(r["original_market_name"])])),
                            commodity_count=int(r["commodity_count"]),
                            reporting_dates=int(r["reporting_dates"]),
                            record_count=int(r["record_count"]),
                            first_date=str(r["first_date"]) if pd.notna(r["first_date"]) else None,
                            last_date=str(r["last_date"]) if pd.notna(r["last_date"]) else None,
                            review_status=str(r["review_status"]),
                        )
                    )
                counts["markets"] = len(mdf)

            # 5. Source Files Inventory
            src_csv = reports_dir / "nationwide_source_inventory.csv"
            if src_csv.exists():
                src_df = pd.read_csv(src_csv)
                sess.query(DatasetSourceFileORM).delete()
                for _, r in src_df.iterrows():
                    sess.add(
                        DatasetSourceFileORM(
                            source_name=str(r["source_name"]),
                            dataset_id=str(r["dataset_id"]),
                            dataset_version=str(r["dataset_version"]),
                            relative_path=str(r["relative_path"]),
                            file_format=str(r["format"]),
                            size_bytes=int(r["size_bytes"]) if pd.notna(r["size_bytes"]) else None,
                            sha256=str(r["sha256"]) if pd.notna(r["sha256"]) else None,
                            row_count=int(r["row_count"]) if pd.notna(r["row_count"]) else None,
                            readable=bool(r["readable"]),
                            status=str(r["status"]),
                        )
                    )
                counts["source_files"] = len(src_df)

        return counts

    def query_commodities(
        self,
        search: Optional[str] = None,
        category: Optional[str] = None,
        state: Optional[str] = None,
        market_id: Optional[str] = None,
        forecast_eligible: Optional[bool] = None,
        sort_by: str = "total_records",
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        with self.session() as sess:
            q = sess.query(CommodityMasterORM)
            if search:
                like = f"%{search.strip().lower()}%"
                q = q.filter(
                    func.lower(CommodityMasterORM.canonical_name).like(like)
                    | func.lower(CommodityMasterORM.original_name).like(like)
                    | func.lower(CommodityMasterORM.category).like(like)
                    | func.lower(CommodityMasterORM.alias_names_json).like(like)
                    | func.lower(CommodityMasterORM.varieties_json).like(like)
                )
            if category:
                q = q.filter(func.lower(CommodityMasterORM.category) == category.strip().lower())
            if state:
                q = q.filter(
                    func.lower(CommodityMasterORM.available_states_json).like(
                        f'%"{state.strip().lower()}"%'
                    )
                )
            if forecast_eligible is not None:
                q = q.filter(CommodityMasterORM.forecast_eligible == forecast_eligible)

            # Never hide commodities from the national catalogue when market_id is selected;
            # instead compute per-commodity market availability flags.
            market_commodities: set[str] = set()
            market_forecast_commodities: set[str] = set()
            if market_id:
                elig_rows = (
                    sess.query(ForecastEligibilityORM.commodity_name, ForecastEligibilityORM.eligible)
                    .filter(func.lower(ForecastEligibilityORM.market_id) == market_id.strip().lower())
                    .all()
                )
                for c_name, elig in elig_rows:
                    if c_name:
                        market_commodities.add(str(c_name).strip().lower())
                        if elig:
                            market_forecast_commodities.add(str(c_name).strip().lower())

            total = q.count()
            sort_cols = {
                "total_records": CommodityMasterORM.total_records,
                "name": CommodityMasterORM.canonical_name,
                "market_count": CommodityMasterORM.market_count,
                "state_count": CommodityMasterORM.state_count,
                "last_date": CommodityMasterORM.last_date,
            }
            col = sort_cols.get(sort_by, CommodityMasterORM.total_records)
            order = col.asc() if sort_dir.lower() == "asc" else col.desc()
            offset = (max(page, 1) - 1) * page_size
            rows = (
                q.order_by(order, CommodityMasterORM.canonical_name.asc())
                .offset(offset)
                .limit(page_size)
                .all()
            )
            items = []
            for r in rows:
                c_low = r.canonical_name.strip().lower()
                has_hist = r.total_records > 0
                has_recent = bool(r.last_date and r.last_date >= "2025-01-01")
                has_mkt = (
                    (c_low in market_commodities or r.original_name.strip().lower() in market_commodities)
                    if market_id
                    else has_hist
                )
                fc_avail = (
                    (c_low in market_forecast_commodities)
                    if market_id
                    else bool(r.forecast_eligible or r.is_pilot_crop)
                )
                items.append(
                    {
                        "id": r.slug,
                        "numeric_id": r.id,
                        "original_name": r.original_name,
                        "name_en": r.canonical_name,
                        "canonical_name": r.canonical_name,
                        "name_gu": CROP_LOCALIZATION.get(r.canonical_name, {}).get(
                            "gu", r.canonical_name
                        ),
                        "name_hi": CROP_LOCALIZATION.get(r.canonical_name, {}).get(
                            "hi", r.canonical_name
                        ),
                        "source_commodity_code": r.source_commodity_code,
                        "category": r.category,
                        "alias_names": json.loads(r.alias_names_json or "[]"),
                        "varieties": json.loads(r.varieties_json or "[]"),
                        "grades": json.loads(r.grades_json or "[]"),
                        "total_records": r.total_records,
                        "valid_records": r.valid_records,
                        "invalid_records": r.invalid_records,
                        "suspicious_records": r.suspicious_records,
                        "first_date": r.first_date,
                        "last_date": r.last_date,
                        "distinct_dates": r.distinct_dates,
                        "state_count": r.state_count,
                        "district_count": r.district_count,
                        "market_count": r.market_count,
                        "available_states": json.loads(r.available_states_json or "[]"),
                        "data_quality_status": r.data_quality_status,
                        "forecast_eligible": r.forecast_eligible,
                        "forecast_eligibility_reason": r.forecast_eligibility_reason,
                        "is_pilot_crop": r.is_pilot_crop,
                        "has_historical_data": has_hist,
                        "has_recent_data": has_recent,
                        "has_market_data": has_mkt,
                        "forecast_available": fc_avail,
                    }
                )
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": max(1, (total + page_size - 1) // page_size),
                "items": items,
            }

    def list_commodity_categories(self) -> list[dict[str, Any]]:
        with self.session() as sess:
            rows = (
                sess.query(
                    CommodityMasterORM.category,
                    func.count(CommodityMasterORM.id),
                    func.sum(CommodityMasterORM.total_records),
                )
                .group_by(CommodityMasterORM.category)
                .order_by(func.sum(CommodityMasterORM.total_records).desc())
                .all()
            )
            return [
                {"category": cat, "commodity_count": int(cnt), "total_records": int(rec or 0)}
                for cat, cnt, rec in rows
            ]

    def get_commodity_detail(self, commodity_id: str) -> Optional[dict[str, Any]]:
        key = commodity_id.strip().lower()
        with self.session() as sess:
            r = (
                sess.query(CommodityMasterORM)
                .filter(
                    (func.lower(CommodityMasterORM.slug) == key)
                    | (func.lower(CommodityMasterORM.canonical_name) == key)
                    | (func.lower(CommodityMasterORM.original_name) == key)
                )
                .first()
            )
            if r is None:
                return None
            return {
                "id": r.slug,
                "numeric_id": r.id,
                "original_name": r.original_name,
                "name_en": r.canonical_name,
                "canonical_name": r.canonical_name,
                "source_commodity_code": r.source_commodity_code,
                "category": r.category,
                "alias_names": json.loads(r.alias_names_json or "[]"),
                "varieties": json.loads(r.varieties_json or "[]"),
                "grades": json.loads(r.grades_json or "[]"),
                "total_records": r.total_records,
                "valid_records": r.valid_records,
                "invalid_records": r.invalid_records,
                "suspicious_records": r.suspicious_records,
                "first_date": r.first_date,
                "last_date": r.last_date,
                "distinct_dates": r.distinct_dates,
                "state_count": r.state_count,
                "district_count": r.district_count,
                "market_count": r.market_count,
                "available_states": json.loads(r.available_states_json or "[]"),
                "data_quality_status": r.data_quality_status,
                "forecast_eligible": r.forecast_eligible,
                "forecast_eligibility_reason": r.forecast_eligibility_reason,
                "is_pilot_crop": r.is_pilot_crop,
            }

    def list_geo_states(self, has_price_data: Optional[bool] = None) -> list[dict[str, Any]]:
        with self.session() as sess:
            q = sess.query(GeoStateORM)
            if has_price_data is not None:
                q = q.filter(GeoStateORM.has_price_data == has_price_data)
            rows = q.order_by(GeoStateORM.record_count.desc(), GeoStateORM.name.asc()).all()
            return [
                {
                    "lgd_code": r.lgd_code,
                    "name": r.name,
                    "type": r.state_type,
                    "iso_code": r.iso_code,
                    "kaggle_aliases": json.loads(r.kaggle_aliases_json or "[]"),
                    "has_price_data": r.has_price_data,
                    "district_count": r.district_count,
                    "price_district_count": r.price_district_count,
                    "market_count": r.market_count,
                    "commodity_count": r.commodity_count,
                    "record_count": r.record_count,
                    "first_date": r.first_date,
                    "last_date": r.last_date,
                }
                for r in rows
            ]

    def query_geo_districts(
        self,
        state: Optional[str] = None,
        state_code: Optional[str] = None,
        state_id: Optional[str] = None,
        has_price_data: Optional[bool] = None,
        search: Optional[str] = None,
        page: int = 1,
        page_size: int = 100,
    ) -> dict[str, Any]:
        eff_state_code = state_id or state_code
        with self.session() as sess:
            q = sess.query(GeoDistrictORM)
            if state:
                q = q.filter(func.lower(GeoDistrictORM.state_name) == state.strip().lower())
            if eff_state_code:
                q = q.filter(GeoDistrictORM.state_lgd_code == eff_state_code.strip().zfill(2))
            if has_price_data is not None:
                q = q.filter(GeoDistrictORM.has_price_data == has_price_data)
            if search:
                like = f"%{search.strip().lower()}%"
                q = q.filter(
                    func.lower(GeoDistrictORM.district_name).like(like)
                    | func.lower(GeoDistrictORM.state_name).like(like)
                )
            total = q.count()
            offset = (max(page, 1) - 1) * page_size
            rows = (
                q.order_by(GeoDistrictORM.record_count.desc(), GeoDistrictORM.district_name.asc())
                .offset(offset)
                .limit(page_size)
                .all()
            )
            items = [
                {
                    "district_id": r.district_lgd_code,
                    "district_lgd_code": r.district_lgd_code,
                    "state_name": r.state_name,
                    "state_id": r.state_lgd_code,
                    "state_lgd_code": r.state_lgd_code,
                    "district_name": r.district_name,
                    "kaggle_district_names": json.loads(r.kaggle_district_names_json or "[]"),
                    "has_price_data": r.has_price_data,
                    "record_count": r.record_count,
                    "market_count": r.market_count,
                    "commodity_count": r.commodity_count,
                    "first_date": r.first_date,
                    "last_date": r.last_date,
                }
                for r in rows
            ]
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": max(1, (total + page_size - 1) // page_size),
                "items": items,
            }

    def query_markets(
        self,
        search: Optional[str] = None,
        state: Optional[str] = None,
        state_id: Optional[str] = None,
        district: Optional[str] = None,
        district_id: Optional[str] = None,
        verification_status: Optional[str] = None,
        sort_by: str = "record_count",
        sort_dir: str = "desc",
        page: int = 1,
        page_size: int = 50,
    ) -> dict[str, Any]:
        with self.session() as sess:
            q = (
                sess.query(MarketORM, MarketCoordinateORM, MarketMasterMetaORM)
                .outerjoin(MarketCoordinateORM, MarketORM.market_id == MarketCoordinateORM.market_id)
                .outerjoin(MarketMasterMetaORM, MarketORM.market_id == MarketMasterMetaORM.market_id)
            )
            if search:
                like = f"%{search.strip().lower()}%"
                q = q.filter(
                    func.lower(MarketORM.name).like(like)
                    | func.lower(MarketORM.district).like(like)
                    | func.lower(MarketORM.state).like(like)
                )
            if state:
                q = q.filter(func.lower(MarketORM.state) == state.strip().lower())
            if state_id:
                q = q.filter(MarketMasterMetaORM.state_lgd_code == state_id.strip().zfill(2))
            if district:
                q = q.filter(func.lower(MarketORM.district) == district.strip().lower())
            if district_id:
                q = q.filter(
                    func.lower(MarketMasterMetaORM.district_lgd_code) == district_id.strip().lower()
                )
            if verification_status:
                q = q.filter(
                    func.lower(MarketCoordinateORM.verification_status)
                    == verification_status.strip().lower()
                )
            total = q.count()
            sort_cols = {
                "record_count": MarketMasterMetaORM.record_count,
                "name": MarketORM.name,
                "commodity_count": MarketMasterMetaORM.commodity_count,
                "last_date": MarketMasterMetaORM.last_date,
            }
            col = sort_cols.get(sort_by, MarketMasterMetaORM.record_count)
            order = col.asc() if sort_dir.lower() == "asc" else col.desc()
            offset = (max(page, 1) - 1) * page_size
            rows = q.order_by(order, MarketORM.name.asc()).offset(offset).limit(page_size).all()
            items = [
                {
                    "market_id": m.market_id,
                    "name": m.name,
                    "original_name": meta.original_market_name if meta else m.name,
                    "name_gu": m.name_gu or m.name,
                    "name_hi": m.name_hi or m.name,
                    "district": m.district,
                    "state": m.state,
                    "state_id": meta.state_lgd_code if meta else None,
                    "state_lgd_code": meta.state_lgd_code if meta else None,
                    "district_id": meta.district_lgd_code if meta else None,
                    "district_lgd_code": meta.district_lgd_code if meta else None,
                    "latitude": coord.latitude if coord else None,
                    "longitude": coord.longitude if coord else None,
                    "coordinate_source": coord.coordinate_source if coord else "unverified",
                    "verification_status": coord.verification_status if coord else "unverified",
                    "review_status": meta.review_status if meta else "unverified",
                    "commodity_count": meta.commodity_count if meta else 0,
                    "reporting_dates": meta.reporting_dates if meta else 0,
                    "record_count": meta.record_count if meta else 0,
                    "first_date": meta.first_date if meta else None,
                    "last_date": meta.last_date if meta else None,
                    "aliases": json.loads(meta.aliases_json) if meta and meta.aliases_json else [],
                }
                for m, coord, meta in rows
            ]
            return {
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": max(1, (total + page_size - 1) // page_size),
                "items": items,
            }

    def list_source_files(self) -> list[dict[str, Any]]:
        with self.session() as sess:
            rows = sess.query(DatasetSourceFileORM).order_by(DatasetSourceFileORM.relative_path.asc()).all()
            return [
                {
                    "source_name": r.source_name,
                    "dataset_id": r.dataset_id,
                    "dataset_version": r.dataset_version,
                    "relative_path": r.relative_path,
                    "format": r.file_format,
                    "size_bytes": r.size_bytes,
                    "sha256": r.sha256,
                    "row_count": r.row_count,
                    "readable": r.readable,
                    "status": r.status,
                }
                for r in rows
            ]
