"""ML price forecasting and forecast history endpoints."""

from __future__ import annotations

from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from farmprice.serve.dependencies import get_master_df, get_ml_service, get_store
from farmprice.serve.units import convert_price_record, normalize_display_unit

router = APIRouter(prefix="/api/v1/forecast", tags=["Forecasting"])

_FORECAST_PRICE_FIELDS = (
    "current_price",
    "predicted_price",
    "expected_change",
    "lower_prediction_bound",
    "upper_prediction_bound",
    "interval_width",
)


@router.get("")
def get_forecast(
    crop: str = Query(..., min_length=1),
    market: str = Query(..., min_length=1),
    horizon_days: int = Query(7, ge=1, le=90),
    as_of_date: Optional[str] = Query(default=None),
    include_all_horizons: bool = Query(False),
    unit: str = Query(default="quintal"),
    store: Any = Depends(get_store),
    master_df: pd.DataFrame = Depends(get_master_df),
    ml_service: Any = Depends(get_ml_service),
) -> dict[str, Any]:
    norm_unit = normalize_display_unit(unit)
    risk_res, ctx = ml_service.get_forecast(
        master_df=master_df,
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
            detail=ctx.get("reason", f"Unable to generate forecast for {crop} at {market}"),
        )

    raw_payload = risk_res.to_dict()
    raw_payload.setdefault("price_unit", "Rs./Quintal")
    payload = convert_price_record(
        raw_payload, target_unit=norm_unit, price_fields=_FORECAST_PRICE_FIELDS
    )
    payload["uncertainty_disclaimer_gu"] = (
        f"અંદાજિત ભાવ (₹{payload['predicted_price']:.2f} {payload['display_unit']}) "
        "અગાઉના વલણ પર આધારિત છે; "
        f"₹{payload['lower_prediction_bound']:.2f} થી "
        f"₹{payload['upper_prediction_bound']:.2f} ની રેન્જ ભાવની ગેરંટી નથી."
    )
    payload["uncertainty_disclaimer_hi"] = (
        f"अनुमानित भाव (₹{payload['predicted_price']:.2f} {payload['display_unit']}) "
        "पिछले रुझान पर आधारित है; "
        f"₹{payload['lower_prediction_bound']:.2f} से "
        f"₹{payload['upper_prediction_bound']:.2f} की सीमा भाव की गारंटी नहीं है।"
    )
    payload["cached"] = bool(ctx.get("cached", False))

    if include_all_horizons:
        horizons_out: dict[str, Any] = {}
        for h in (7, 14, 30):
            if h == horizon_days:
                horizons_out[str(h)] = convert_price_record(
                    {**risk_res.to_dict(), "price_unit": "Rs./Quintal"},
                    target_unit=norm_unit,
                    price_fields=_FORECAST_PRICE_FIELDS,
                )
                continue
            h_res, _ = ml_service.get_forecast(
                master_df=master_df,
                crop=crop,
                market=market,
                horizon_days=h,
                as_of_date=as_of_date,
                store=store,
            )
            if h_res is not None:
                horizons_out[str(h)] = convert_price_record(
                    {**h_res.to_dict(), "price_unit": "Rs./Quintal"},
                    target_unit=norm_unit,
                    price_fields=_FORECAST_PRICE_FIELDS,
                )
        payload["horizons"] = horizons_out

    return payload


@router.get("/history")
def forecast_history(
    crop: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    horizon_days: Optional[int] = Query(default=None, ge=1, le=90),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    if not hasattr(store, "get_forecast_history"):
        return {"total": 0, "limit": limit, "offset": offset, "items": []}
    items, total = store.get_forecast_history(
        crop=crop,
        market=market,
        horizon_days=horizon_days,
        limit=limit,
        offset=offset,
    )
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": items,
    }
