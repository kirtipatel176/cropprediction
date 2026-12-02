"""Latest mandi prices and historical price explorer endpoints."""

from __future__ import annotations

from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, Depends, Query, Request, Response

from farmprice.serve.dependencies import (
    get_market_service,
    get_nationwide_engine,
    get_optional_master_df,
    get_store,
)
from farmprice.serve.units import normalize_display_unit

router = APIRouter(prefix="/api/v1/prices", tags=["Prices"])


def _use_nationwide(request: Request, engine: Any) -> bool:
    return bool(
        getattr(request.app.state, "use_nationwide_archive", False)
        and engine is not None
        and engine._has_archive()
    )


def _resolve_geo_filters(
    store: Any,
    state: Optional[str],
    state_id: Optional[str],
    district: Optional[str],
    district_id: Optional[str],
    market: Optional[str],
    market_id: Optional[str],
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    eff_state, eff_district, eff_market = state, district, market
    if market_id and not eff_market and hasattr(store, "get_market"):
        mkt = store.get_market(market_id)
        if mkt:
            eff_market = mkt.get("name")
            eff_district = eff_district or mkt.get("district")
            eff_state = eff_state or mkt.get("state")
    if state_id and not eff_state and hasattr(store, "list_geo_states"):
        code = state_id.strip().zfill(2)
        for s in store.list_geo_states():
            if str(s.get("lgd_code", "")).zfill(2) == code:
                eff_state = str(s.get("name"))
                break
    if district_id and not eff_district and hasattr(store, "query_geo_districts"):
        d_res = store.query_geo_districts(state_code=state_id, page=1, page_size=1000)
        for d in d_res.get("items", []):
            if str(d.get("district_lgd_code", "")).lower() == district_id.strip().lower():
                eff_district = str(d.get("district_name"))
                eff_state = eff_state or str(d.get("state_name"))
                break
    return eff_state, eff_district, eff_market


@router.get("")
@router.get("/latest")
def latest_prices(
    request: Request,
    state: Optional[str] = Query(default=None),
    state_id: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    district_id: Optional[str] = Query(default=None),
    crop: Optional[str] = Query(default=None),
    commodity: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    market_id: Optional[str] = Query(default=None),
    variety: Optional[str] = Query(default=None),
    unit: str = Query(default="quintal"),
    page: Optional[int] = Query(default=None, ge=1),
    page_size: Optional[int] = Query(default=None, ge=1, le=500),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    store: Any = Depends(get_store),
    master_df: pd.DataFrame = Depends(get_optional_master_df),
    market_service: Any = Depends(get_market_service),
    engine: Any = Depends(get_nationwide_engine),
) -> dict[str, Any]:
    norm_unit = normalize_display_unit(unit)
    eff_commodity = commodity or crop
    eff_state, eff_district, eff_market = _resolve_geo_filters(
        store, state, state_id, district, district_id, market, market_id
    )
    eff_size = page_size or limit
    eff_page = page if page is not None else (offset // eff_size) + 1

    if _use_nationwide(request, engine):
        res = engine.get_latest_prices(
            state=eff_state,
            district=eff_district,
            market=eff_market,
            commodity=eff_commodity,
            variety=variety,
            unit=norm_unit,
            page=eff_page,
            page_size=eff_size,
        )
        res["limit"] = eff_size
        res["offset"] = (eff_page - 1) * eff_size
        return res

    return market_service.get_latest_prices(
        master_df=master_df,
        crop=eff_commodity,
        state=eff_state,
        district=eff_district,
        market=eff_market or market_id,
        variety=variety,
        unit=norm_unit,
        limit=eff_size,
        offset=(eff_page - 1) * eff_size,
    )


@router.get("/history")
def price_history(
    request: Request,
    crop: Optional[str] = Query(default=None),
    commodity: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    state_id: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    district_id: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    market_id: Optional[str] = Query(default=None),
    variety: Optional[str] = Query(default=None),
    grade: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    recent_days: Optional[int] = Query(default=None, ge=1, le=3650),
    unit: str = Query(default="quintal"),
    sort_by: str = Query(default="arrival_date"),
    sort_dir: str = Query(default="asc"),
    page: Optional[int] = Query(default=None, ge=1),
    page_size: Optional[int] = Query(default=None, ge=1, le=2000),
    limit: int = Query(365, ge=1, le=2000),
    offset: int = Query(0, ge=0),
    store: Any = Depends(get_store),
    master_df: pd.DataFrame = Depends(get_optional_master_df),
    market_service: Any = Depends(get_market_service),
    engine: Any = Depends(get_nationwide_engine),
) -> dict[str, Any]:
    norm_unit = normalize_display_unit(unit)
    eff_commodity = commodity or crop
    eff_state, eff_district, eff_market = _resolve_geo_filters(
        store, state, state_id, district, district_id, market, market_id
    )
    eff_size = page_size or limit
    eff_page = page if page is not None else (offset // eff_size) + 1

    if _use_nationwide(request, engine):
        res = engine.get_price_history(
            state=eff_state,
            district=eff_district,
            market=eff_market,
            commodity=eff_commodity,
            variety=variety,
            grade=grade,
            start_date=start_date,
            end_date=end_date,
            recent_days=recent_days,
            unit=norm_unit,
            sort_by=sort_by,
            sort_dir=sort_dir,
            page=eff_page,
            page_size=eff_size,
        )
        res["limit"] = eff_size
        res["offset"] = (eff_page - 1) * eff_size
        return res

    return market_service.get_price_history(
        master_df=master_df,
        crop=eff_commodity or "Onion",
        state=eff_state,
        district=eff_district,
        market=eff_market or market_id,
        variety=variety,
        start_date=start_date,
        end_date=end_date,
        unit=norm_unit,
        sort_dir=sort_dir,
        limit=eff_size,
        offset=(eff_page - 1) * eff_size,
    )


@router.get("/search")
def search_prices(
    q: str = Query(..., min_length=1),
    state: Optional[str] = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    engine: Any = Depends(get_nationwide_engine),
) -> dict[str, Any]:
    return engine.search_prices(q=q, state=state, page=page, page_size=page_size)


@router.get("/export")
def export_prices(
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    commodity: Optional[str] = Query(default=None),
    crop: Optional[str] = Query(default=None),
    variety: Optional[str] = Query(default=None),
    grade: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    max_rows: int = Query(10000, ge=1, le=50000),
    engine: Any = Depends(get_nationwide_engine),
) -> Response:
    csv_text = engine.export_prices_csv(
        state=state,
        district=district,
        market=market,
        commodity=commodity or crop,
        variety=variety,
        grade=grade,
        start_date=start_date,
        end_date=end_date,
        max_rows=max_rows,
    )
    return Response(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=farmprice_historical_prices.csv"},
    )
