"""Market (APMC mandi) registry and coordinate endpoints."""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from farmprice.serve.dependencies import get_market_service, get_store

router = APIRouter(prefix="/api/v1/markets", tags=["Markets"])


@router.get("")
def list_markets(
    search: Optional[str] = Query(default=None),
    state: Optional[str] = Query(default=None),
    state_id: Optional[str] = Query(default=None),
    district: Optional[str] = Query(default=None),
    district_id: Optional[str] = Query(default=None),
    verification_status: Optional[str] = Query(default=None),
    sort_by: str = Query(default="record_count"),
    sort_dir: str = Query(default="desc"),
    page: Optional[int] = Query(default=None, ge=1),
    page_size: Optional[int] = Query(default=None, ge=1, le=500),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    store: Any = Depends(get_store),
    market_service: Any = Depends(get_market_service),
) -> dict[str, Any]:
    if hasattr(store, "query_markets") and (
        search
        or state
        or state_id
        or district_id
        or verification_status
        or page is not None
        or page_size is not None
    ):
        eff_size = page_size or limit
        eff_page = page if page is not None else (offset // eff_size) + 1
        res = store.query_markets(
            search=search,
            state=state,
            state_id=state_id,
            district=district,
            district_id=district_id,
            verification_status=verification_status,
            sort_by=sort_by,
            sort_dir=sort_dir,
            page=eff_page,
            page_size=eff_size,
        )
        res["limit"] = eff_size
        res["offset"] = (eff_page - 1) * eff_size
        return res

    markets = market_service.list_markets(store=store, district=district)
    total = len(markets)
    eff_limit = page_size or limit
    eff_offset = ((page - 1) * eff_limit) if page is not None else offset
    page_items = markets[eff_offset : eff_offset + eff_limit]
    return {
        "total": total,
        "limit": eff_limit,
        "offset": eff_offset,
        "page": (eff_offset // eff_limit) + 1,
        "page_size": eff_limit,
        "items": page_items,
    }


@router.get("/{market_id}")
def get_market(
    market_id: str,
    store: Any = Depends(get_store),
    market_service: Any = Depends(get_market_service),
) -> dict[str, Any]:
    market = market_service.get_market(market_id=market_id, store=store)
    if market is None:
        raise HTTPException(status_code=404, detail=f"Market '{market_id}' not found")
    return market
