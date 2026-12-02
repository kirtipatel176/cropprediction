"""Market intelligence, mandi comparison, anomaly, risk, and XAI endpoints."""

from __future__ import annotations

from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from farmprice.intelligence.anomaly_detection import detect_market_anomalies
from farmprice.intelligence.explanations import explain_lgbm_forecast
from farmprice.intelligence.mandi_comparison import compare_nearby_mandis
from farmprice.intelligence.market_trends import analyze_market_trends
from farmprice.intelligence.risk_analysis import generate_risk_aware_forecast
from farmprice.serve.dependencies import (
    get_cfg,
    get_market_service,
    get_master_df,
    get_ml_service,
    get_nationwide_engine,
    get_store,
)
from farmprice.serve.services.ai_explainer import generate_ai_market_explanation
from farmprice.serve.units import UNIT_DISPLAY_LABELS, convert_price_record, normalize_display_unit

router = APIRouter(prefix="/api/v1/intelligence", tags=["Market Intelligence"])


@router.get("/mandi-comparison")
def mandi_comparison_endpoint(
    crop: str = Query(..., min_length=1),
    origin_market: Optional[str] = Query(default=None),
    farmer_lat: Optional[float] = Query(default=None, ge=-90, le=90),
    farmer_lon: Optional[float] = Query(default=None, ge=-180, le=180),
    variety: Optional[str] = Query(default=None),
    quantity_quintals: float = Query(20.0, gt=0),
    vehicle_type: Optional[str] = Query(default=None),
    max_distance_km: Optional[float] = Query(default=None, gt=0),
    as_of_date: Optional[str] = Query(default=None),
    df: pd.DataFrame = Depends(get_master_df),
    cfg: dict[str, Any] = Depends(get_cfg),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    try:
        res = compare_nearby_mandis(
            prices_df=df,
            crop=crop,
            farmer_lat=farmer_lat,
            farmer_lon=farmer_lon,
            origin_market=origin_market,
            variety=variety,
            quantity_quintals=quantity_quintals,
            as_of_date=as_of_date,
            max_distance_km=max_distance_km,
            vehicle_type=vehicle_type,
            cfg=cfg,
        )
        out = res.to_dict()
        if hasattr(store, "save_mandi_comparison"):
            try:
                store.save_mandi_comparison(out)
            except Exception:
                pass
        return out
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/market-trends")
def market_trends_endpoint(
    crop: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    as_of_date: Optional[str] = Query(default=None),
    anomaly_lookback_days: int = Query(30, ge=1, le=365),
    df: pd.DataFrame = Depends(get_master_df),
) -> dict[str, Any]:
    return analyze_market_trends(
        master_df=df,
        crop=crop,
        market=market,
        as_of_date=as_of_date,
        anomaly_lookback_days=anomaly_lookback_days,
    )


@router.get("/anomalies")
def anomalies_endpoint(
    crop: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    lookback_days: int = Query(60, ge=1, le=1095),
    as_of_date: Optional[str] = Query(default=None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    df: pd.DataFrame = Depends(get_master_df),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    recs = detect_market_anomalies(
        master_df=df,
        crop=crop,
        market=market,
        lookback_days=lookback_days,
        as_of_date=as_of_date,
    )
    all_dicts = [r.to_dict() for r in recs]
    if all_dicts and hasattr(store, "save_anomalies"):
        try:
            store.save_anomalies(all_dicts[:50])
        except Exception:
            pass
    page = all_dicts[offset : offset + limit]
    return {
        "count": len(all_dicts),
        "limit": limit,
        "offset": offset,
        "anomalies": page,
    }


@router.get("/risk-analysis")
def risk_analysis_endpoint(
    crop: str = Query(..., min_length=1),
    market: str = Query(..., min_length=1),
    horizon_days: int = Query(7, ge=1, le=90),
    as_of_date: Optional[str] = Query(default=None),
    df: pd.DataFrame = Depends(get_master_df),
    store: Any = Depends(get_store),
    ml_service: Any = Depends(get_ml_service),
) -> dict[str, Any]:
    risk_res, ctx = ml_service.get_forecast(
        master_df=df,
        crop=crop,
        market=market,
        horizon_days=horizon_days,
        as_of_date=as_of_date,
        store=store,
    )
    if risk_res is None:
        status_code = 503 if ctx.get("status") == "model_unavailable" else 404
        raise HTTPException(
            status_code=status_code,
            detail=ctx.get(
                "reason", f"Insufficient historical data to forecast {crop} at {market}"
            ),
        )
    return risk_res.to_dict()


@router.get("/explanation")
def explanation_endpoint(
    crop: str = Query(..., min_length=1),
    market: str = Query(..., min_length=1),
    horizon_days: int = Query(7, ge=1, le=90),
    as_of_date: Optional[str] = Query(default=None),
    df: pd.DataFrame = Depends(get_master_df),
    cfg: dict[str, Any] = Depends(get_cfg),
    ml_service: Any = Depends(get_ml_service),
) -> dict[str, Any]:
    risk_res, ctx = generate_risk_aware_forecast(
        master_df=df,
        crop=crop,
        market=market,
        horizon_days=horizon_days,
        as_of_date=as_of_date,
        models_dir=ml_service.models_dir,
        cfg=cfg,
        allow_dynamic_fit=not ml_service.strict_pretrained,
    )
    if risk_res is None or "model" not in ctx:
        raise HTTPException(
            status_code=404,
            detail=f"Unable to generate forecast explanation for {crop} at {market}",
        )
    exp = explain_lgbm_forecast(
        model=ctx["model"],
        feature_row=ctx["feature_row"],
        crop=risk_res.crop,
        market=risk_res.market,
        horizon_days=horizon_days,
        model_version=risk_res.model_version,
        reliability=risk_res.reliability,
    )
    return exp.to_dict()


class AiSummaryRequest(BaseModel):
    crop: str
    state: Optional[str] = None
    district: Optional[str] = None
    market: Optional[str] = None
    unit: str = "quintal"
    lang: str = "en"
    question: Optional[str] = None


@router.post("/ai-summary")
def ai_market_summary_endpoint(
    payload: AiSummaryRequest,
    request: Request,
    df: pd.DataFrame = Depends(get_master_df),
    market_service: Any = Depends(get_market_service),
    ml_service: Any = Depends(get_ml_service),
    engine: Any = Depends(get_nationwide_engine),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    norm_unit = normalize_display_unit(payload.unit)
    use_nat = bool(
        getattr(request.app.state, "use_nationwide_archive", False)
        and engine is not None
        and engine._has_archive()
    )

    if use_nat:
        latest_res = engine.get_latest_prices(
            state=payload.state,
            district=payload.district,
            market=payload.market,
            commodity=payload.crop,
            unit=norm_unit,
            page=1,
            page_size=5,
        )
    else:
        latest_res = market_service.get_latest_prices(
            master_df=df,
            crop=payload.crop,
            state=payload.state,
            district=payload.district,
            market=payload.market,
            unit=norm_unit,
            limit=5,
        )

    items = latest_res.get("items", [])
    top = items[0] if items else {}
    q_lower = (payload.question or "").lower()
    wants_extreme = any(
        w in q_lower
        for w in ("highest", "max", "maximum", "peak", "top", "lowest", "min", "minimum")
    )
    highest_obs: Optional[dict[str, Any]] = None
    lowest_obs: Optional[dict[str, Any]] = None
    if wants_extreme:
        if use_nat:
            hi_res = engine.get_price_history(
                state=payload.state,
                district=payload.district,
                market=payload.market,
                commodity=payload.crop,
                unit=norm_unit,
                sort_by="modal_price",
                sort_dir="desc",
                page=1,
                page_size=1,
            )
            lo_res = engine.get_price_history(
                state=payload.state,
                district=payload.district,
                market=payload.market,
                commodity=payload.crop,
                unit=norm_unit,
                sort_by="modal_price",
                sort_dir="asc",
                page=1,
                page_size=1,
            )
            highest_obs = hi_res.get("items", [None])[0]
            lowest_obs = lo_res.get("items", [None])[0]
        else:
            hist_all = market_service.get_price_history(
                master_df=df,
                crop=payload.crop,
                state=payload.state,
                district=payload.district,
                market=payload.market,
                unit=norm_unit,
                limit=2000,
            ).get("items", [])
            if hist_all:
                highest_obs = max(hist_all, key=lambda r: float(r.get("modal_price") or 0))
                lowest_obs = min(hist_all, key=lambda r: float(r.get("modal_price") or 0))

    fc_payload: Optional[dict[str, Any]] = None
    if payload.market:
        risk_res, _ = ml_service.get_forecast(
            master_df=df,
            crop=payload.crop,
            market=payload.market,
            horizon_days=7,
            store=store,
        )
        if risk_res is not None:
            fc_payload = convert_price_record(
                {**risk_res.to_dict(), "price_unit": "Rs./Quintal"},
                target_unit=norm_unit,
                price_fields=(
                    "current_price",
                    "predicted_price",
                    "lower_prediction_bound",
                    "upper_prediction_bound",
                ),
            )

    location_parts = [p for p in (payload.market, payload.district, payload.state) if p]
    context = {
        "crop": payload.crop,
        "location": ", ".join(location_parts) if location_parts else "India",
        "display_unit": top.get("display_unit") or UNIT_DISPLAY_LABELS[norm_unit],
        "latest_date": top.get("date"),
        "latest_market": top.get("market"),
        "latest_district": top.get("district"),
        "latest_state": top.get("state"),
        "latest_modal_price": top.get("modal_price"),
        "min_price": top.get("min_price"),
        "max_price": top.get("max_price"),
        "price_change_pct": top.get("price_change_pct"),
        "freshness_status": top.get("freshness_status"),
        "recent_observations": [
            {
                "market": r.get("market"),
                "district": r.get("district"),
                "state": r.get("state"),
                "date": r.get("date"),
                "modal_price": r.get("modal_price"),
                "min_price": r.get("min_price"),
                "max_price": r.get("max_price"),
            }
            for r in items[:5]
        ],
        "highest_observed": (
            {
                "market": highest_obs.get("market"),
                "district": highest_obs.get("district"),
                "state": highest_obs.get("state"),
                "date": highest_obs.get("date"),
                "modal_price": highest_obs.get("modal_price"),
            }
            if highest_obs
            else None
        ),
        "lowest_observed": (
            {
                "market": lowest_obs.get("market"),
                "district": lowest_obs.get("district"),
                "state": lowest_obs.get("state"),
                "date": lowest_obs.get("date"),
                "modal_price": lowest_obs.get("modal_price"),
            }
            if lowest_obs
            else None
        ),
        "forecast_predicted_price": fc_payload.get("predicted_price") if fc_payload else None,
        "forecast_lower_bound": fc_payload.get("lower_prediction_bound") if fc_payload else None,
        "forecast_upper_bound": fc_payload.get("upper_prediction_bound") if fc_payload else None,
    }
    return generate_ai_market_explanation(
        context=context,
        lang=payload.lang,
        question=payload.question,
    )
