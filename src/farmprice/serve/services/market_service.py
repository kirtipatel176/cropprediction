"""Market, crop, and historical price query service with TTL caching and pagination."""

from __future__ import annotations

import time
from typing import Any, Optional

import pandas as pd

from farmprice.clean.markets import (
    build_market_registry,
    normalize_commodity_name,
    normalize_market_name,
)
from farmprice.serve.database import CROP_LOCALIZATION, MARKET_LOCALIZATION
from farmprice.serve.units import convert_price_record, normalize_display_unit


class MarketDataService:
    """Provides normalized crop, market, and paginated historical price queries."""

    def __init__(self, cfg: dict[str, Any], ttl_seconds: int = 120) -> None:
        self.cfg = cfg
        self.ttl_seconds = ttl_seconds
        self._cache: dict[str, tuple[float, Any]] = {}

    def _cache_get(self, key: str) -> Optional[Any]:
        item = self._cache.get(key)
        if item is None:
            return None
        ts, val = item
        if time.monotonic() - ts > self.ttl_seconds:
            del self._cache[key]
            return None
        return val

    def _cache_set(self, key: str, val: Any) -> Any:
        self._cache[key] = (time.monotonic(), val)
        return val

    def list_crops(self, store: Any, master_df: pd.DataFrame) -> list[dict[str, Any]]:
        if hasattr(store, "list_crops"):
            db_crops = store.list_crops()
            if db_crops:
                return db_crops

        intel_crops = self.cfg.get("intelligence", {}).get("crops", {})
        crop_names = [normalize_commodity_name(c["name"]) for c in self.cfg.get("crops", [])]
        if not master_df.empty and "commodity" in master_df.columns:
            for c_val in master_df["commodity"].dropna().unique():
                nc = normalize_commodity_name(c_val)
                if nc not in crop_names:
                    crop_names.append(nc)

        out: list[dict[str, Any]] = []
        for name in sorted(set(crop_names)):
            meta = intel_crops.get(name, {})
            loc = CROP_LOCALIZATION.get(name, {"gu": name, "hi": name})
            varieties: list[str] = []
            if not master_df.empty and "variety" in master_df.columns:
                sub = master_df[
                    master_df["commodity"].map(normalize_commodity_name).str.casefold()
                    == name.casefold()
                ]
                varieties = sorted({str(v) for v in sub["variety"].dropna().unique() if str(v)})
            out.append(
                {
                    "id": name.lower().replace(" ", "_"),
                    "name_en": name,
                    "name_gu": loc["gu"],
                    "name_hi": loc["hi"],
                    "perishability": meta.get("perishability", "medium"),
                    "spoilage_rate_per_week": float(meta.get("spoilage_rate_per_week", 0.015)),
                    "storage_cost_per_quintal_per_week": float(
                        meta.get("storage_cost_per_quintal_per_week", 25.0)
                    ),
                    "max_safe_holding_days": int(meta.get("max_safe_holding_days", 30)),
                    "varieties": varieties,
                }
            )
        return out

    def get_crop(
        self, crop_id: str, store: Any, master_df: pd.DataFrame
    ) -> Optional[dict[str, Any]]:
        key = crop_id.strip().lower()
        for c in self.list_crops(store=store, master_df=master_df):
            if c["id"] == key or c["name_en"].lower() == key or str(c.get("numeric_id", "")) == key:
                return c
        return None

    def list_markets(self, store: Any, district: Optional[str] = None) -> list[dict[str, Any]]:
        if hasattr(store, "list_markets"):
            db_mkts = store.list_markets(district=district)
            if db_mkts:
                return db_mkts

        reg = build_market_registry(self.cfg)
        out: list[dict[str, Any]] = []
        for _, row in reg.iterrows():
            if district and str(row["district"]).casefold() != district.strip().casefold():
                continue
            mkt_id = str(row["market_id"])
            loc = MARKET_LOCALIZATION.get(mkt_id, {})
            out.append(
                {
                    "market_id": mkt_id,
                    "name": str(row["market"]),
                    "name_gu": loc.get("gu", str(row["market"])),
                    "name_hi": loc.get("hi", str(row["market"])),
                    "district": str(row["district"]),
                    "state": str(row["state"]),
                    "latitude": float(row["latitude"]) if pd.notna(row["latitude"]) else None,
                    "longitude": float(row["longitude"]) if pd.notna(row["longitude"]) else None,
                    "coordinate_source": str(row["coordinate_source"]),
                    "verification_status": str(row["verification_status"]),
                }
            )
        return out

    def get_market(self, market_id: str, store: Any) -> Optional[dict[str, Any]]:
        if hasattr(store, "get_market"):
            found = store.get_market(market_id)
            if found is not None:
                return found
        key = market_id.strip().casefold()
        for m in self.list_markets(store=store):
            if m["market_id"].casefold() == key or m["name"].casefold() == key:
                return m
        return None

    def get_latest_prices(
        self,
        master_df: pd.DataFrame,
        crop: Optional[str] = None,
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
        variety: Optional[str] = None,
        unit: str = "quintal",
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        norm_unit = normalize_display_unit(unit)
        if master_df.empty:
            return {"total": 0, "limit": limit, "offset": offset, "unit": norm_unit, "items": []}

        work = master_df.copy()
        work["date"] = pd.to_datetime(work["date"], errors="coerce")
        work = work.dropna(subset=["date", "modal_price"])
        work["commodity_norm"] = work["commodity"].map(normalize_commodity_name)
        work["market_norm"] = work["market"].map(normalize_market_name)

        if crop:
            nc = normalize_commodity_name(crop).casefold()
            work = work[work["commodity_norm"].str.casefold() == nc]
        if state and "state" in work.columns:
            st_cf = state.strip().casefold()
            work = work[work["state"].astype(str).str.strip().str.casefold() == st_cf]
        if district and "district" in work.columns:
            dist_cf = district.strip().casefold()
            work = work[work["district"].astype(str).str.strip().str.casefold() == dist_cf]
        if market:
            m_cf = market.strip().casefold()
            nm = normalize_market_name(market).casefold()
            work = work[
                (work["market_norm"].str.casefold() == nm)
                | (work.get("market_id", pd.Series("", index=work.index)).str.casefold() == m_cf)
            ]
        if variety:
            nv = variety.strip().casefold()
            work = work[
                work.get("variety", pd.Series("", index=work.index)).astype(str).str.casefold()
                == nv
            ]

        if work.empty:
            return {"total": 0, "limit": limit, "offset": offset, "unit": norm_unit, "items": []}

        work = work.sort_values("date")
        group_cols = ["market_id", "commodity_norm"] if "market_id" in work.columns else ["market_norm", "commodity_norm"]
        work["prev_modal_price"] = work.groupby(group_cols)["modal_price"].shift(1)

        latest_rows = (
            work.groupby(group_cols, as_index=False)
            .last()
            .sort_values(["date", "commodity_norm", "market_norm"], ascending=[False, True, True])
        )
        total = int(len(latest_rows))
        page = latest_rows.iloc[offset : offset + limit]
        today_ts = pd.Timestamp.today().normalize()

        items = []
        for _, r in page.iterrows():
            obs_ts = pd.Timestamp(r["date"]).normalize()
            days_old = max(0, int((today_ts - obs_ts).days))
            freshness = "fresh" if days_old <= 3 else ("aging" if days_old <= 14 else "stale")
            prev_p = float(r["prev_modal_price"]) if pd.notna(r.get("prev_modal_price")) else None
            curr_p = float(r["modal_price"])
            change_pct = (
                round(((curr_p - prev_p) / prev_p) * 100.0, 2)
                if prev_p is not None and prev_p > 0
                else None
            )
            raw_item = {
                "date": str(obs_ts.date()),
                "market_id": str(r.get("market_id", "")),
                "market": str(r["market_norm"]),
                "state": str(r.get("state", "Gujarat")),
                "district": str(r.get("district", "")),
                "crop": str(r["commodity_norm"]),
                "commodity": str(r["commodity_norm"]),
                "variety": str(r.get("variety", "Other")),
                "grade": str(r.get("grade", "FAQ")),
                "min_price": round(float(r["min_price"]), 2)
                if pd.notna(r.get("min_price"))
                else None,
                "max_price": round(float(r["max_price"]), 2)
                if pd.notna(r.get("max_price"))
                else None,
                "modal_price": round(curr_p, 2),
                "previous_modal_price": round(prev_p, 2) if prev_p is not None else None,
                "price_change_pct": change_pct,
                "unit": str(r.get("unit") or "Rs./Quintal"),
                "price_unit": str(r.get("unit") or "Rs./Quintal"),
                "source_name": str(r.get("source") or r.get("source_name") or "master_dataset"),
                "data_quality_flag": str(r.get("data_quality_flag") or "ok"),
                "days_since_update": days_old,
                "freshness_status": freshness,
                "rain_mm": round(float(r["rain_mm"]), 2) if pd.notna(r.get("rain_mm")) else None,
                "temperature_max": (
                    round(float(r["temperature_max"]), 1)
                    if pd.notna(r.get("temperature_max"))
                    else None
                ),
                "temperature_min": (
                    round(float(r["temperature_min"]), 1)
                    if pd.notna(r.get("temperature_min"))
                    else None
                ),
            }
            items.append(
                convert_price_record(
                    raw_item,
                    target_unit=norm_unit,
                    price_fields=("min_price", "max_price", "modal_price", "previous_modal_price"),
                )
            )
        return {"total": total, "limit": limit, "offset": offset, "unit": norm_unit, "items": items}

    def get_price_history(
        self,
        master_df: pd.DataFrame,
        crop: str,
        state: Optional[str] = None,
        district: Optional[str] = None,
        market: Optional[str] = None,
        variety: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        unit: str = "quintal",
        sort_dir: str = "asc",
        limit: int = 365,
        offset: int = 0,
    ) -> dict[str, Any]:
        norm_unit = normalize_display_unit(unit)
        if master_df.empty:
            return {
                "total": 0,
                "limit": limit,
                "offset": offset,
                "unit": norm_unit,
                "summary": {},
                "items": [],
            }

        work = master_df.copy()
        work["date"] = pd.to_datetime(work["date"], errors="coerce")
        work = work.dropna(subset=["date", "modal_price"])
        work["commodity_norm"] = work["commodity"].map(normalize_commodity_name)
        work["market_norm"] = work["market"].map(normalize_market_name)

        nc = normalize_commodity_name(crop).casefold()
        work = work[work["commodity_norm"].str.casefold() == nc]
        if state and "state" in work.columns:
            st_cf = state.strip().casefold()
            work = work[work["state"].astype(str).str.strip().str.casefold() == st_cf]
        if district and "district" in work.columns:
            dist_cf = district.strip().casefold()
            work = work[work["district"].astype(str).str.strip().str.casefold() == dist_cf]
        if market:
            m_cf = market.strip().casefold()
            nm = normalize_market_name(market).casefold()
            work = work[
                (work["market_norm"].str.casefold() == nm)
                | (work.get("market_id", pd.Series("", index=work.index)).str.casefold() == m_cf)
            ]
        if variety and variety.strip().lower() != "all":
            nv = variety.strip().casefold()
            work = work[
                work.get("variety", pd.Series("", index=work.index)).astype(str).str.casefold()
                == nv
            ]

        if start_date:
            work = work[work["date"] >= pd.Timestamp(start_date)]
        if end_date:
            work = work[work["date"] <= pd.Timestamp(end_date)]

        if work.empty:
            return {
                "total": 0,
                "limit": limit,
                "offset": offset,
                "unit": norm_unit,
                "summary": {},
                "items": [],
            }

        ascending = sort_dir.strip().lower() != "desc"
        work = work.sort_values("date", ascending=ascending)
        total = int(len(work))

        # Summary computed in chronological order then converted if supported
        chrono = work.sort_values("date", ascending=True)
        raw_summary = {
            "crop": normalize_commodity_name(crop),
            "market": normalize_market_name(market) if market else "All Markets",
            "min_price": round(float(chrono["modal_price"].min()), 2),
            "max_price": round(float(chrono["modal_price"].max()), 2),
            "avg_modal_price": round(float(chrono["modal_price"].mean()), 2),
            "latest_modal_price": round(float(chrono["modal_price"].iloc[-1]), 2),
            "start_date": str(chrono["date"].min().date()),
            "end_date": str(chrono["date"].max().date()),
            "observations": total,
            "price_unit": str(chrono.get("unit", pd.Series("Rs./Quintal")).iloc[0] or "Rs./Quintal"),
        }
        summary = convert_price_record(
            raw_summary,
            target_unit=norm_unit,
            price_fields=("min_price", "max_price", "avg_modal_price", "latest_modal_price"),
        )

        page = work.iloc[offset : offset + limit]
        items = [
            convert_price_record(
                {
                    "date": str(pd.Timestamp(r["date"]).date()),
                    "market_id": str(r.get("market_id", "")),
                    "market": str(r["market_norm"]),
                    "state": str(r.get("state", "Gujarat")),
                    "district": str(r.get("district", "")),
                    "commodity": str(r["commodity_norm"]),
                    "variety": str(r.get("variety", "Other")),
                    "grade": str(r.get("grade", "FAQ")),
                    "min_price": round(float(r["min_price"]), 2)
                    if pd.notna(r.get("min_price"))
                    else None,
                    "max_price": round(float(r["max_price"]), 2)
                    if pd.notna(r.get("max_price"))
                    else None,
                    "modal_price": round(float(r["modal_price"]), 2),
                    "price_unit": str(r.get("unit") or "Rs./Quintal"),
                    "source_name": str(r.get("source") or r.get("source_name") or "master_dataset"),
                    "rain_mm": round(float(r["rain_mm"]), 2) if pd.notna(r.get("rain_mm")) else None,
                    "temperature_max": (
                        round(float(r["temperature_max"]), 1)
                        if pd.notna(r.get("temperature_max"))
                        else None
                    ),
                },
                target_unit=norm_unit,
            )
            for _, r in page.iterrows()
        ]
        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "unit": norm_unit,
            "summary": summary,
            "items": items,
        }
