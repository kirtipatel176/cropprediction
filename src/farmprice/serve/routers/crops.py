"""Crop catalog and variety endpoints."""

from __future__ import annotations

from typing import Any, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from farmprice.serve.dependencies import get_market_service, get_optional_master_df, get_store

router = APIRouter(prefix="/api/v1/crops", tags=["Crops"])


@router.get("")
def list_crops(
    search: Optional[str] = Query(default=None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    store: Any = Depends(get_store),
    master_df: pd.DataFrame = Depends(get_optional_master_df),
    market_service: Any = Depends(get_market_service),
) -> dict[str, Any]:
    crops = market_service.list_crops(store=store, master_df=master_df)
    if search:
        q = search.strip().lower()
        crops = [
            c
            for c in crops
            if q in str(c.get("name_en", "")).lower()
            or q in str(c.get("name_gu", "")).lower()
            or q in str(c.get("name_hi", "")).lower()
        ]
    total = len(crops)
    page = crops[offset : offset + limit]
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": page,
    }


@router.get("/{crop_id}")
def get_crop(
    crop_id: str,
    store: Any = Depends(get_store),
    master_df: pd.DataFrame = Depends(get_optional_master_df),
    market_service: Any = Depends(get_market_service),
) -> dict[str, Any]:
    crop = market_service.get_crop(crop_id=crop_id, store=store, master_df=master_df)
    if crop is None:
        raise HTTPException(status_code=404, detail=f"Crop '{crop_id}' not found")
    return crop
