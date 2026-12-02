"""Farmer selling recommendation, consent, and legacy advisory endpoints."""

from __future__ import annotations

import logging
from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request

from farmprice.advice.decision_engine import FarmerContext, evaluate_farmer_decision
from farmprice.advice.messages import render_message
from farmprice.intelligence.explanations import explain_lgbm_forecast, explain_recommendation
from farmprice.intelligence.mandi_comparison import compare_nearby_mandis
from farmprice.intelligence.risk_analysis import generate_risk_aware_forecast
from farmprice.serve.authentication import verify_api_key
from farmprice.serve.dependencies import (
    get_cfg,
    get_master_df,
    get_ml_service,
    get_store,
    resolve_request_user_id,
)
from farmprice.serve.schemas.advice import RecommendationRequest
from farmprice.serve.schemas.common import ConsentRequest

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Decision Support"])


@router.get("/advice", tags=["Legacy Advisory"])
def advice(
    crop: str = Query(..., min_length=1),
    market: str = Query(..., min_length=1),
    lang: str = Query("gu", min_length=2, max_length=5),
    horizon: int = Query(7, ge=1, le=90),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    row = store.get_advice(crop=crop, market=market, horizon=horizon)
    if row is None:
        raise HTTPException(status_code=404, detail="No advice available")
    return render_message(row, lang=lang)


@router.post("/consent", tags=["Consent"])
def consent(payload: ConsentRequest, store: Any = Depends(get_store)) -> dict[str, Any]:
    if not payload.consented:
        raise HTTPException(status_code=400, detail="Explicit consent is required")
    store.save_consent(
        user_id=payload.user_id,
        consented=payload.consented,
        lang=payload.lang,
    )
    return {"status": "saved", "user_id": payload.user_id, "consented": True}


@router.post(
    "/api/v1/advice/recommendation",
    dependencies=[Depends(verify_api_key)],
)
def recommendation_endpoint(
    payload: RecommendationRequest,
    request: Request,
    df: pd.DataFrame = Depends(get_master_df),
    cfg: dict[str, Any] = Depends(get_cfg),
    store: Any = Depends(get_store),
    ml_service: Any = Depends(get_ml_service),
) -> dict[str, Any]:
    # Try cached forecast first; if model needed for TreeSHAP explanation, load cached model
    risk_res, ctx = generate_risk_aware_forecast(
        master_df=df,
        crop=payload.crop,
        market=payload.current_market,
        horizon_days=payload.horizon_days,
        as_of_date=payload.as_of_date,
        models_dir=ml_service.models_dir,
        cfg=cfg,
        allow_dynamic_fit=not ml_service.strict_pretrained,
    )

    mandi_comp = None
    if payload.include_nearby_mandis and payload.harvest_quantity_quintals:
        try:
            mandi_comp = compare_nearby_mandis(
                prices_df=df,
                crop=payload.crop,
                farmer_lat=payload.farmer_lat,
                farmer_lon=payload.farmer_lon,
                origin_market=payload.current_market,
                quantity_quintals=payload.harvest_quantity_quintals,
                as_of_date=payload.as_of_date,
                vehicle_type=payload.vehicle_type,
                cfg=cfg,
            )
        except ValueError as exc:
            logger.warning("Nearby mandi comparison skipped: %s", exc)

    farmer = FarmerContext(
        crop=payload.crop,
        current_market=payload.current_market,
        harvest_quantity_quintals=payload.harvest_quantity_quintals,
        crop_quality=payload.crop_quality,
        harvest_date=payload.harvest_date,
        storage_available=payload.storage_available,
        storage_capacity_quintals=payload.storage_capacity_quintals,
        storage_cost_per_quintal_per_week=payload.storage_cost_per_quintal_per_week,
        transport_cost_per_quintal=payload.transport_cost_per_quintal,
        expected_selling_expenses_per_quintal=payload.expected_selling_expenses_per_quintal,
        immediate_cash_required=payload.immediate_cash_required,
        crop_perishability=payload.crop_perishability,
        spoilage_rate_per_week=payload.spoilage_rate_per_week,
        max_waiting_days=payload.max_waiting_days,
        farmer_lat=payload.farmer_lat,
        farmer_lon=payload.farmer_lon,
        vehicle_type=payload.vehicle_type,
        consent_given=payload.consent_given,
    )
    dataset_version = getattr(request.app.state, "dataset_version", "unknown")
    decision = evaluate_farmer_decision(
        farmer=farmer,
        risk_result=risk_res,
        mandi_comparison=mandi_comp,
        cfg=cfg,
        dataset_version=dataset_version,
    )
    forecast_exp = (
        explain_lgbm_forecast(
            model=ctx["model"],
            feature_row=ctx["feature_row"],
            crop=decision.crop,
            market=decision.current_market,
            horizon_days=decision.horizon_days,
            model_version=risk_res.model_version,
            reliability=risk_res.reliability,
        )
        if risk_res is not None and "model" in ctx
        else None
    )
    combined_exp = explain_recommendation(decision, forecast_exp)
    decision_dict = decision.to_dict()

    # Persist only when user explicitly consented (either on payload or stored consent)
    if payload.user_id and (payload.consent_given or store.get_consent(payload.user_id)):
        if payload.consent_given:
            store.save_consent(user_id=payload.user_id, consented=True, lang=payload.lang)
        forecast_id = None
        if risk_res is not None and hasattr(store, "save_forecast"):
            try:
                mkt_id = ml_service.resolve_market_id(payload.current_market)
                forecast_id = store.save_forecast(
                    risk_res.to_dict(), market_id=mkt_id, dataset_version=dataset_version
                )
            except Exception:
                forecast_id = None

        if hasattr(store, "save_risk_analysis") and risk_res is not None:
            ra_id = store.save_risk_analysis(risk_res.to_dict(), dataset_version=dataset_version)
        else:
            ra_id = None
        if hasattr(store, "save_recommendation"):
            try:
                store.save_recommendation(
                    user_id=payload.user_id,
                    decision_dict=decision_dict,
                    risk_analysis_id=ra_id,
                    explanation_dict=combined_exp,
                    forecast_id=forecast_id,
                )
            except TypeError:
                store.save_recommendation(
                    user_id=payload.user_id,
                    decision_dict=decision_dict,
                    risk_analysis_id=ra_id,
                    explanation_dict=combined_exp,
                )

    return {
        "decision": decision_dict,
        "risk_analysis": risk_res.to_dict() if risk_res else None,
        "explanation": combined_exp,
    }


@router.get(
    "/api/v1/advice/history",
    dependencies=[Depends(verify_api_key)],
)
def advice_history_endpoint(
    user_id: Optional[str] = Query(default=None, min_length=1),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    authorization: Optional[str] = Header(default=None),
    x_user_id: Optional[str] = Header(default=None),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    resolved_uid = resolve_request_user_id(
        user_id_param=user_id,
        authorization=authorization,
        x_user_id=x_user_id,
    )
    if not store.get_consent(resolved_uid):
        raise HTTPException(
            status_code=403, detail="User consent required to access personalized history"
        )
    if not hasattr(store, "get_recommendation_history"):
        return {"count": 0, "history": []}
    try:
        records = store.get_recommendation_history(user_id=resolved_uid, limit=limit, offset=offset)
    except TypeError:
        records = store.get_recommendation_history(user_id=resolved_uid, limit=limit)

    sanitized = [
        {k: v for k, v in rec.items() if k not in {"farmer_lat", "farmer_lon", "user_id"}}
        for rec in records
    ]
    return {"count": len(sanitized), "limit": limit, "offset": offset, "history": sanitized}
