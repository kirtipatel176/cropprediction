"""System, database, ML model, and pipeline health endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, Depends, Request

from farmprice.serve.dependencies import get_ml_service, get_optional_master_df, get_store

router = APIRouter(tags=["System Health"])


@router.get("/health")
def health(store: Any = Depends(get_store)) -> dict[str, Any]:
    return {
        "status": "ok",
        "latest_price_date": store.latest_price_date(),
    }


@router.get("/health/database")
def health_database(store: Any = Depends(get_store)) -> dict[str, Any]:
    if hasattr(store, "check_health"):
        return store.check_health()
    return {
        "status": "ok",
        "dialect": "in_memory",
        "latest_price_date": store.latest_price_date(),
    }


@router.get("/health/model")
def health_model(ml_service: Any = Depends(get_ml_service)) -> dict[str, Any]:
    return ml_service.get_model_health()


@router.get("/health/pipeline")
def health_pipeline(
    request: Request,
    store: Any = Depends(get_store),
    master_df: pd.DataFrame = Depends(get_optional_master_df),
) -> dict[str, Any]:
    latest_date = store.latest_price_date()
    days_stale: Optional[int] = None
    freshness_status = "unknown"
    if latest_date:
        try:
            ref_today = pd.Timestamp.today().normalize()
            data_ts = pd.Timestamp(latest_date).normalize()
            days_stale = max(0, int((ref_today - data_ts).days))
            stale_thresh = int(
                request.app.state.cfg.get("intelligence", {}).get("stale_days_threshold", 3)
            )
            freshness_status = "fresh" if days_stale <= stale_thresh else "stale"
        except Exception:
            freshness_status = "unknown"

    runs = (
        store.get_latest_pipeline_runs(limit=5)
        if hasattr(store, "get_latest_pipeline_runs")
        else []
    )
    return {
        "status": "ok" if not master_df.empty else "degraded",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "dataset_version": getattr(request.app.state, "dataset_version", "unknown"),
        "master_rows": int(len(master_df)),
        "latest_price_date": latest_date,
        "days_since_latest_price": days_stale,
        "data_freshness": freshness_status,
        "recent_runs": runs,
    }
