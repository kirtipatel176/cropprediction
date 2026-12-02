"""Nationwide commodity, geography, coverage, analytics, ML eligibility, and admin endpoints."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query, Response

from farmprice.serve.dependencies import get_nationwide_engine, get_store

router = APIRouter(tags=["Nationwide Dataset"])


# --- Commodities ---
@router.get("/api/v1/commodities")
def list_commodities(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    market_id: Optional[str] = Query(default=None),
    forecast_eligible: Optional[bool] = Query(default=None),
    sort_by: str = Query(default="total_records"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    if hasattr(store, "query_commodities"):
        return store.query_commodities(
            search=search,
            category=category,
            state=state,
            market_id=market_id,
            forecast_eligible=forecast_eligible,
            sort_by=sort_by,
            sort_dir=sort_dir,
            page=page,
            page_size=page_size,
        )
    return {"total": 0, "page": page, "page_size": page_size, "total_pages": 1, "items": []}


@router.get("/api/v1/commodities/categories")
def commodity_categories(store: Any = Depends(get_store)) -> dict[str, Any]:
    items = store.list_commodity_categories() if hasattr(store, "list_commodity_categories") else []
    return {"total": len(items), "items": items}


@router.get("/api/v1/commodities/{commodity_id}")
def get_commodity_detail(
    commodity_id: str,
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    if hasattr(store, "get_commodity_detail"):
        item = store.get_commodity_detail(commodity_id)
        if item is not None:
            return item
    raise HTTPException(status_code=404, detail=f"Commodity '{commodity_id}' not found")


# --- Geography (LGD 28 States + 8 UTs + Districts) ---
@router.get("/api/v1/geography/states")
def list_geography_states(
    has_price_data: Optional[bool] = Query(default=None),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    items = (
        store.list_geo_states(has_price_data=has_price_data)
        if hasattr(store, "list_geo_states")
        else []
    )
    return {
        "total": len(items),
        "states_count": sum(1 for s in items if s.get("type") == "State"),
        "ut_count": sum(1 for s in items if s.get("type") == "Union Territory"),
        "with_price_data_count": sum(1 for s in items if s.get("has_price_data")),
        "items": items,
    }


@router.get("/api/v1/geography/districts")
def list_geography_districts(
    state: Optional[str] = Query(default=None),
    state_code: Optional[str] = Query(default=None),
    state_id: Optional[str] = Query(default=None),
    has_price_data: Optional[bool] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=1000),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    if hasattr(store, "query_geo_districts"):
        return store.query_geo_districts(
            state=state,
            state_code=state_code,
            state_id=state_id,
            has_price_data=has_price_data,
            search=search,
            page=page,
            page_size=page_size,
        )
    return {"total": 0, "page": page, "page_size": page_size, "total_pages": 1, "items": []}


# --- Coverage ---
@router.get("/api/v1/coverage/india")
def coverage_india(
    store: Any = Depends(get_store),
    engine: Any = Depends(get_nationwide_engine),
) -> dict[str, Any]:
    return engine.get_coverage_india(store=store)


@router.get("/api/v1/coverage/commodities")
def coverage_commodities(
    search: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    if hasattr(store, "query_commodities"):
        return store.query_commodities(
            search=search, category=category, page=page, page_size=page_size
        )
    return {"total": 0, "page": page, "page_size": page_size, "items": []}


@router.get("/api/v1/coverage/states")
def coverage_states(store: Any = Depends(get_store)) -> dict[str, Any]:
    items = store.list_geo_states() if hasattr(store, "list_geo_states") else []
    return {"total": len(items), "items": items}


@router.get("/api/v1/coverage/markets")
def coverage_markets(
    search: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=500),
    store: Any = Depends(get_store),
) -> dict[str, Any]:
    if hasattr(store, "query_markets"):
        return store.query_markets(
            search=search, state=state, district=district, page=page, page_size=page_size
        )
    return {"total": 0, "page": page, "page_size": page_size, "items": []}


# --- Nationwide Analytics ---
@router.get("/api/v1/analytics/trends")
def analytics_trends(
    commodity: str = Query(..., min_length=1),
    state: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    granularity: str = Query(default="monthly", pattern="^(daily|monthly|yearly)$"),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    engine: Any = Depends(get_nationwide_engine),
) -> dict[str, Any]:
    return engine.get_analytics_trends(
        commodity=commodity,
        state=state,
        district=district,
        market=market,
        granularity=granularity,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/api/v1/analytics/seasonal")
def analytics_seasonal(
    commodity: str = Query(..., min_length=1),
    state: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    engine: Any = Depends(get_nationwide_engine),
) -> dict[str, Any]:
    return engine.get_analytics_seasonal(
        commodity=commodity,
        state=state,
        market=market,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/api/v1/analytics/volatility")
def analytics_volatility(
    commodity: str = Query(..., min_length=1),
    state: Optional[str] = Query(default=None),
    market: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    engine: Any = Depends(get_nationwide_engine),
) -> dict[str, Any]:
    return engine.get_analytics_volatility(
        commodity=commodity,
        state=state,
        market=market,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/api/v1/analytics/market-comparison")
def analytics_market_comparison(
    commodity: str = Query(..., min_length=1),
    state: Optional[str] = Query(default=None),
    start_date: Optional[str] = Query(default=None),
    end_date: Optional[str] = Query(default=None),
    limit: int = Query(25, ge=1, le=100),
    engine: Any = Depends(get_nationwide_engine),
) -> dict[str, Any]:
    return engine.get_analytics_market_comparison(
        commodity=commodity,
        state=state,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )


# --- ML Forecast Eligibility ---
@router.get("/api/v1/ml/eligibility")
def ml_eligibility(
    commodity: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    eligible_only: Optional[bool] = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    engine: Any = Depends(get_nationwide_engine),
) -> dict[str, Any]:
    return engine.get_forecast_eligibility(
        commodity=commodity,
        state=state,
        eligible_only=eligible_only,
        page=page,
        page_size=page_size,
    )


# --- Admin Data Management ---
@router.get("/api/v1/admin/overview")
def admin_overview(
    store: Any = Depends(get_store),
    engine: Any = Depends(get_nationwide_engine),
) -> dict[str, Any]:
    coverage = engine.get_coverage_india(store=store)
    pipeline_runs = store.get_latest_pipeline_runs(limit=10) if hasattr(store, "get_latest_pipeline_runs") else []
    return {
        "coverage": coverage,
        "pipeline_runs": pipeline_runs,
    }


@router.get("/api/v1/admin/sources")
def admin_sources(store: Any = Depends(get_store)) -> dict[str, Any]:
    files = store.list_source_files() if hasattr(store, "list_source_files") else []
    return {"total": len(files), "items": files}


@router.get("/api/v1/admin/reconciliation")
def admin_reconciliation(
    limit: int = Query(50, ge=1, le=500),
) -> dict[str, Any]:
    p8_dir = Path("data/reports/phase8")
    out: dict[str, Any] = {"conflicts": [], "unresolved_identity": [], "source_precedence": [], "source_overlap": []}
    for name in out:
        path = p8_dir / f"{name}.csv"
        if path.exists():
            df = pd.read_csv(path).head(limit)
            out[name] = df.where(pd.notna(df), None).to_dict(orient="records")
    return out


@router.get("/api/v1/admin/export")
def admin_export(
    kind: str = Query(default="commodities", pattern="^(commodities|markets|states|districts|sources)$"),
    store: Any = Depends(get_store),
) -> Response:
    if kind == "commodities" and hasattr(store, "query_commodities"):
        rows = store.query_commodities(page=1, page_size=1000)["items"]
    elif kind == "markets" and hasattr(store, "query_markets"):
        rows = store.query_markets(page=1, page_size=10000)["items"]
    elif kind == "states" and hasattr(store, "list_geo_states"):
        rows = store.list_geo_states()
    elif kind == "districts" and hasattr(store, "query_geo_districts"):
        rows = store.query_geo_districts(page=1, page_size=2000)["items"]
    elif kind == "sources" and hasattr(store, "list_source_files"):
        rows = store.list_source_files()
    else:
        rows = []

    buf = io.StringIO()
    if rows:
        flat_rows = [
            {k: (json.dumps(v) if isinstance(v, (list, dict)) else v) for k, v in r.items()}
            for r in rows
        ]
        writer = csv.DictWriter(buf, fieldnames=list(flat_rows[0].keys()))
        writer.writeheader()
        writer.writerows(flat_rows)
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=farmprice_{kind}.csv"},
    )
