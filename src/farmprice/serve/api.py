"""FastAPI application factory for FarmPrice Advisor (Phases 1-5)."""

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
from typing import Any, Optional, Protocol

import pandas as pd
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from farmprice.config import load_config
from farmprice.intelligence.alerts import AlertDispatcher
from farmprice.serve.bot import make_channel_sender
from farmprice.serve.database import DatabaseStore
from farmprice.serve.middleware import (
    RateLimitMiddleware,
    SecurityHeadersMiddleware,
    StructuredLoggingMiddleware,
)
from farmprice.serve.routers import (
    advice_router,
    crops_router,
    farmer_router,
    forecast_router,
    health_router,
    intelligence_router,
    markets_router,
    nationwide_router,
    notifications_router,
    prices_router,
)
from farmprice.serve.services import (
    MarketDataService,
    MLModelService,
    NotificationService,
)
from farmprice.serve.services.nationwide_engine import NationwidePriceEngine

logger = logging.getLogger(__name__)


def _load_dotenv_if_present() -> None:
    """Load key=value pairs from .env into os.environ without overriding existing env vars."""
    env_path = Path(".env")
    if not env_path.exists():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            key = k.strip()
            val = v.strip().strip('"').strip("'")
            if key:
                os.environ.setdefault(key, val)
    except Exception as exc:
        logger.warning("Failed to load .env: %s", exc)


_load_dotenv_if_present()


class AdviceStore(Protocol):
    """Storage interface for cached advice, intelligence records, and user consent."""

    def latest_price_date(self) -> Optional[str]: ...

    def get_advice(self, crop: str, market: str, horizon: int) -> Optional[dict[str, Any]]: ...

    def save_consent(self, user_id: str, consented: bool, lang: str) -> None: ...

    def get_consent(self, user_id: str) -> bool: ...


class InMemoryAdviceStore:
    """Lightweight store retained strictly for isolated unit tests."""

    def __init__(self) -> None:
        self._advice: dict[tuple[str, str, int], dict[str, Any]] = {}
        self._consent: dict[str, dict[str, Any]] = {}
        self._latest_date: Optional[str] = None
        self._risk_analyses: list[dict[str, Any]] = []
        self._recommendations: dict[str, list[dict[str, Any]]] = {}
        self._alert_subs: dict[str, dict[str, Any]] = {}
        self._notifications: list[dict[str, Any]] = []

    def set_latest_price_date(self, value: Optional[str]) -> None:
        self._latest_date = value

    def latest_price_date(self) -> Optional[str]:
        return self._latest_date

    def put_advice(self, row: dict[str, Any]) -> None:
        key = (str(row["crop"]), str(row["market"]), int(row["horizon"]))
        self._advice[key] = row

    def get_advice(self, crop: str, market: str, horizon: int) -> Optional[dict[str, Any]]:
        return self._advice.get((crop, market, horizon))

    def save_consent(
        self, user_id: str, consented: bool, lang: str = "gu", consent_type: str = "default"
    ) -> None:
        del consent_type
        self._consent[user_id] = {"consented": consented, "lang": lang}

    def get_consent(self, user_id: str) -> bool:
        record = self._consent.get(user_id)
        return bool(record and record.get("consented"))

    def save_risk_analysis(
        self, risk_dict: dict[str, Any], dataset_version: Optional[str] = None
    ) -> int:
        rec = {**risk_dict, "dataset_version": dataset_version}
        self._risk_analyses.append(rec)
        return len(self._risk_analyses)

    def save_recommendation(
        self,
        user_id: str,
        decision_dict: dict[str, Any],
        risk_analysis_id: Optional[int] = None,
        explanation_dict: Optional[dict[str, Any]] = None,
        forecast_id: Optional[int] = None,
    ) -> int:
        entry = {
            **decision_dict,
            "risk_analysis_id": risk_analysis_id,
            "forecast_id": forecast_id,
            "explanation_summary": explanation_dict,
        }
        user_hist = self._recommendations.setdefault(user_id, [])
        user_hist.insert(0, entry)
        return len(user_hist)

    def get_recommendation_history(
        self, user_id: str, limit: int = 20, offset: int = 0
    ) -> list[dict[str, Any]]:
        return list(self._recommendations.get(user_id, [])[offset : offset + limit])

    def save_alert_subscription(self, prefs_dict: dict[str, Any]) -> None:
        self._alert_subs[str(prefs_dict["user_id"])] = dict(prefs_dict)

    def get_alert_subscription(self, user_id: str) -> Optional[dict[str, Any]]:
        sub = self._alert_subs.get(user_id)
        return dict(sub) if sub else None

    def save_notification_history(
        self, alert_dict: dict[str, Any], lang: str = "gu", channel: str = "telegram"
    ) -> None:
        self._notifications.append({**alert_dict, "lang": lang, "channel": channel})


def _dataset_version_from_df(df: pd.DataFrame) -> str:
    if df.empty:
        return "empty"
    sig = f"{len(df)}|{df['date'].min()}|{df['date'].max()}"
    return hashlib.sha256(sig.encode("utf-8")).hexdigest()[:12]


def _load_default_master_df(cfg: dict[str, Any]) -> pd.DataFrame:
    paths_cfg = cfg.get("project", {}).get("paths", {})
    processed_dir = Path(paths_cfg.get("processed_dir", "data/processed"))
    master_path = processed_dir / "master_dataset.parquet"
    if master_path.exists():
        return pd.read_parquet(master_path)
    return pd.DataFrame()


def _resolve_database_url(database_url: Optional[str]) -> str:
    if database_url:
        return database_url
    env_url = os.getenv("DATABASE_URL", "").strip()
    if env_url:
        return env_url
    return "sqlite:///data/farmprice.db"


def create_app(
    store: Optional[AdviceStore] = None,
    master_df: Optional[pd.DataFrame] = None,
    cfg: Optional[dict[str, Any]] = None,
    models_dir: Path | Optional[str] = None,
    database_url: Optional[str] = None,
    sync_db_seed: bool = False,
) -> FastAPI:
    """Create FastAPI application with persistent database, services, middleware, and routers."""
    resolved_cfg = cfg or load_config()
    resolved_models_dir = (
        resolved_cfg.get("project", {}).get("paths", {}).get("models_dir", "models")
    )
    if models_dir is not None:
        resolved_models_dir = models_dir

    if store is not None:
        active_store: Any = store
    else:
        active_store = DatabaseStore(_resolve_database_url(database_url))

    data_df = master_df.copy() if master_df is not None else _load_default_master_df(resolved_cfg)
    if not data_df.empty and active_store.latest_price_date() is None:
        max_dt = pd.to_datetime(data_df["date"], errors="coerce").max()
        if pd.notna(max_dt) and hasattr(active_store, "set_latest_price_date"):
            active_store.set_latest_price_date(str(max_dt.date()))

    # Sync lightweight reference tables (crops, markets, coordinates, model registry)
    if hasattr(active_store, "sync_reference_data"):
        try:
            active_store.sync_reference_data(resolved_cfg)
        except Exception as exc:
            logger.warning("Reference data sync skipped: %s", exc)

    ml_service = MLModelService(
        models_dir=resolved_models_dir,
        cfg=resolved_cfg,
        dataset_version=_dataset_version_from_df(data_df),
    )
    if hasattr(active_store, "sync_model_registry") and ml_service._registry.get("entries"):
        try:
            active_store.sync_model_registry(ml_service._registry)
        except Exception as exc:
            logger.warning("Model registry sync skipped: %s", exc)

    if sync_db_seed and not data_df.empty and hasattr(active_store, "sync_master_dataframe"):
        active_store.sync_master_dataframe(data_df, limit_if_populated=True)

    application = FastAPI(
        title="FarmPrice Advisor",
        version="1.0.0",
        description=(
            "Agricultural Market Intelligence, Forecasting, and Farmer Decision Support Platform"
        ),
    )

    cors_raw = os.getenv(
        "FARMPRICE_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).strip()
    cors_origins = [o.strip() for o in cors_raw.split(",") if o.strip()]
    application.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )
    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(StructuredLoggingMiddleware)
    application.add_middleware(RateLimitMiddleware)

    dispatcher = AlertDispatcher(sender_fn=make_channel_sender(active_store))
    application.state.store = active_store
    application.state.master_df = data_df
    application.state.cfg = resolved_cfg
    application.state.models_dir = resolved_models_dir
    application.state.alert_dispatcher = dispatcher
    application.state.dataset_version = _dataset_version_from_df(data_df)
    application.state.ml_service = ml_service
    application.state.market_service = MarketDataService(resolved_cfg)
    application.state.notification_service = NotificationService(dispatcher=dispatcher)
    application.state.nationwide_engine = NationwidePriceEngine()
    application.state.use_nationwide_archive = master_df is None

    for r in (
        health_router,
        crops_router,
        markets_router,
        prices_router,
        forecast_router,
        intelligence_router,
        advice_router,
        farmer_router,
        notifications_router,
        nationwide_router,
    ):
        application.include_router(r)

    return application


app = create_app()
