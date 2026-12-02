"""Module 1: Nearby Mandi Comparison Engine.

Compares commodity prices across verified nearby mandis using distance-aware,
quantity-aware, and vehicle-aware transport and APMC expense models.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd

from farmprice.clean.markets import (
    build_market_registry,
    is_valid_coordinates,
    normalize_commodity_name,
    normalize_market_name,
    normalize_variety_name,
)
from farmprice.config import load_config

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate great-circle distance in kilometers between two WGS84 coordinates."""
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lam = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lam / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
    return EARTH_RADIUS_KM * c


@dataclass(frozen=True)
class TransportCostModel:
    """Configurable cost model for mandi transport and selling expenses.

    Transport costs vary by vehicle capacity, base trip fee, per-km rate,
    road distance multiplier, and quantity sold (since fixed trip fees amortize
    across quintals and large lots require multiple trips).
    """

    vehicle_type: str = "pickup_mini_truck"
    vehicle_capacity_quintals: float = 20.0
    base_trip_fee_inr: float = 400.0
    per_km_rate_inr: float = 22.0
    road_detour_factor: float = 1.25
    loading_per_quintal: float = 15.0
    unloading_per_quintal: float = 15.0
    commission_pct: float = 1.0
    other_per_quintal: float = 10.0

    @classmethod
    def from_config(
        cls,
        cfg: dict[str, Any] | None = None,
        vehicle_type: str | None = None,
        overrides: dict[str, Any] | None = None,
    ) -> TransportCostModel:
        """Build a TransportCostModel from config.yaml with optional overrides."""
        resolved_cfg = cfg or load_config()
        intel_cfg = resolved_cfg.get("intelligence", {})
        vehicles = intel_cfg.get("vehicles", {})
        v_name = vehicle_type or str(intel_cfg.get("default_vehicle", "pickup_mini_truck"))
        v_cfg = vehicles.get(v_name, {})
        c_cfg = intel_cfg.get("costs", {})

        params: dict[str, Any] = {
            "vehicle_type": v_name,
            "vehicle_capacity_quintals": float(v_cfg.get("capacity_quintals", 20.0)),
            "base_trip_fee_inr": float(v_cfg.get("base_fee_inr", 400.0)),
            "per_km_rate_inr": float(v_cfg.get("per_km_rate_inr", 22.0)),
            "road_detour_factor": float(intel_cfg.get("road_detour_factor", 1.25)),
            "loading_per_quintal": float(c_cfg.get("loading_per_quintal", 15.0)),
            "unloading_per_quintal": float(c_cfg.get("unloading_per_quintal", 15.0)),
            "commission_pct": float(c_cfg.get("commission_pct", 1.0)),
            "other_per_quintal": float(c_cfg.get("other_per_quintal", 10.0)),
        }
        if overrides:
            for k, v in overrides.items():
                if v is not None and k in params:
                    params[k] = float(v) if k != "vehicle_type" else str(v)
        return cls(**params)

    def estimate_expenses_per_quintal(
        self,
        distance_km: float,
        quantity_quintals: float,
        modal_price_per_quintal: float,
    ) -> dict[str, float]:
        """Compute itemized selling expenses (INR/quintal) and total lot expense."""
        if quantity_quintals <= 0:
            raise ValueError("quantity_quintals must be positive")
        if distance_km < 0:
            raise ValueError("distance_km must be non-negative")
        if modal_price_per_quintal < 0:
            raise ValueError("modal_price_per_quintal must be non-negative")
        if self.vehicle_capacity_quintals <= 0:
            raise ValueError("vehicle_capacity_quintals must be positive")

        road_km = distance_km * self.road_detour_factor
        # Local intra-mandi deliveries (< 1 km) avoid long-haul per-km charges
        if road_km <= 0.5:
            trips = max(1, math.ceil(quantity_quintals / self.vehicle_capacity_quintals))
            total_transport = trips * (self.base_trip_fee_inr * 0.5)
        else:
            trips = max(1, math.ceil(quantity_quintals / self.vehicle_capacity_quintals))
            trip_cost = self.base_trip_fee_inr + road_km * self.per_km_rate_inr
            total_transport = trips * trip_cost

        transport_per_qtl = total_transport / quantity_quintals
        loading_per_qtl = self.loading_per_quintal
        unloading_per_qtl = self.unloading_per_quintal
        commission_per_qtl = modal_price_per_quintal * (self.commission_pct / 100.0)
        other_per_qtl = self.other_per_quintal

        total_per_qtl = (
            transport_per_qtl
            + loading_per_qtl
            + unloading_per_qtl
            + commission_per_qtl
            + other_per_qtl
        )
        return {
            "road_distance_km": round(road_km, 2),
            "trips_required": float(trips),
            "transport_cost_per_quintal": round(transport_per_qtl, 2),
            "loading_cost_per_quintal": round(loading_per_qtl, 2),
            "unloading_cost_per_quintal": round(unloading_per_qtl, 2),
            "commission_per_quintal": round(commission_per_qtl, 2),
            "other_costs_per_quintal": round(other_per_qtl, 2),
            "total_expenses_per_quintal": round(total_per_qtl, 2),
            "total_expenses_lot": round(total_per_qtl * quantity_quintals, 2),
        }


@dataclass(frozen=True)
class MandiComparisonEntry:
    """Comparison metrics for a single candidate mandi."""

    market_id: str
    market_name: str
    district: str
    crop: str
    variety: str | None
    unit: str
    distance_km: float | None
    road_distance_km: float | None
    current_price: float | None
    estimated_expenses: float | None
    estimated_net_value: float | None
    estimated_net_lot_value: float | None
    expense_breakdown: dict[str, float]
    price_update_date: str | None
    days_since_update: int | None
    ranking: int | None
    data_reliability_status: str  # fresh | aging | stale | unavailable | unverified_coordinates
    notes: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MandiComparisonResult:
    """Full comparison response across all candidate mandis."""

    crop: str
    variety: str | None
    as_of_date: str
    quantity_quintals: float
    vehicle_type: str
    farmer_location: dict[str, Any]
    best_market: str | None
    best_net_value: float | None
    comparisons: list[MandiComparisonEntry]
    limitations: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "crop": self.crop,
            "variety": self.variety,
            "as_of_date": self.as_of_date,
            "quantity_quintals": self.quantity_quintals,
            "vehicle_type": self.vehicle_type,
            "farmer_location": self.farmer_location,
            "best_market": self.best_market,
            "best_net_value": self.best_net_value,
            "comparisons": [c.to_dict() for c in self.comparisons],
            "limitations": list(self.limitations),
        }


def _resolve_farmer_coords(
    registry: pd.DataFrame,
    farmer_lat: float | None,
    farmer_lon: float | None,
    origin_market: str | None,
) -> tuple[float, float, dict[str, Any]]:
    if farmer_lat is not None and farmer_lon is not None:
        if not is_valid_coordinates(farmer_lat, farmer_lon):
            raise ValueError("Invalid farmer coordinates provided")
        return (
            float(farmer_lat),
            float(farmer_lon),
            {"lat": float(farmer_lat), "lon": float(farmer_lon), "source": "explicit"},
        )

    if origin_market:
        norm_origin = normalize_market_name(origin_market).casefold()
        match = registry[
            (registry["market"].str.casefold() == norm_origin)
            | (registry["market_id"].str.casefold() == origin_market.strip().casefold())
        ]
        if not match.empty:
            row = match.iloc[0]
            if is_valid_coordinates(row["latitude"], row["longitude"]):
                return (
                    float(row["latitude"]),
                    float(row["longitude"]),
                    {
                        "lat": float(row["latitude"]),
                        "lon": float(row["longitude"]),
                        "origin_market": str(row["market"]),
                        "source": "market_registry",
                    },
                )
    raise ValueError("Provide either valid (farmer_lat, farmer_lon) or a verified origin_market")


def _select_latest_market_row(
    mkt_df: pd.DataFrame,
    variety: str | None,
) -> tuple[pd.Series | None, str]:
    """Select the latest valid modal price record, preferring matching variety if provided."""
    if mkt_df.empty:
        return None, "unavailable"

    valid = mkt_df[pd.to_numeric(mkt_df["modal_price"], errors="coerce") > 0].copy()
    if valid.empty:
        return None, "unavailable"

    valid["date"] = pd.to_datetime(valid["date"], errors="coerce")
    valid = valid.dropna(subset=["date"]).sort_values("date")
    if valid.empty:
        return None, "unavailable"

    note = ""
    if variety:
        norm_var = normalize_variety_name(variety).casefold()
        var_col = valid.get("variety", pd.Series("Unknown", index=valid.index))
        var_match = valid[var_col.map(normalize_variety_name).str.casefold() == norm_var]
        if not var_match.empty:
            valid = var_match
        else:
            note = f"Requested variety '{variety}' unavailable; using latest available variety."

    # Check unit equivalence
    if "unit" in valid.columns:
        units = valid["unit"].dropna().astype(str).str.strip().str.lower()
        non_qtl = valid[~units.isin({"rs./quintal", "rs/quintal", "inr/quintal", "quintal", ""})]
        if len(non_qtl) == len(valid) and not units.empty:
            return None, "incompatible_unit"
        if not non_qtl.empty:
            valid = valid[units.isin({"rs./quintal", "rs/quintal", "inr/quintal", "quintal", ""})]

    latest_date = valid["date"].max()
    same_day = valid[valid["date"] == latest_date]
    if len(same_day) == 1:
        return same_day.iloc[0], note

    # Aggregate multiple grades/varieties on the same latest date via median modal price
    agg_row = same_day.iloc[-1].copy()
    agg_row["modal_price"] = float(pd.to_numeric(same_day["modal_price"], errors="coerce").median())
    if not variety and "variety" in same_day.columns:
        agg_row["variety"] = ", ".join(sorted(same_day["variety"].astype(str).unique()))
    return agg_row, note


def compare_nearby_mandis(
    prices_df: pd.DataFrame,
    crop: str,
    farmer_lat: float | None = None,
    farmer_lon: float | None = None,
    origin_market: str | None = None,
    variety: str | None = None,
    quantity_quintals: float = 20.0,
    as_of_date: str | pd.Timestamp | None = None,
    max_distance_km: float | None = None,
    stale_days_threshold: int | None = None,
    cost_model: TransportCostModel | None = None,
    vehicle_type: str | None = None,
    market_registry: pd.DataFrame | None = None,
    cfg: dict[str, Any] | None = None,
) -> MandiComparisonResult:
    """Compare nearby verified mandis and rank them by estimated net selling value."""
    if quantity_quintals <= 0:
        raise ValueError("quantity_quintals must be positive")

    resolved_cfg = cfg or load_config()
    intel_cfg = resolved_cfg.get("intelligence", {})
    stale_thresh = (
        stale_days_threshold
        if stale_days_threshold is not None
        else int(intel_cfg.get("stale_days_threshold", 3))
    )
    warn_thresh = int(intel_cfg.get("warning_stale_days", 1))
    model = cost_model or TransportCostModel.from_config(resolved_cfg, vehicle_type=vehicle_type)

    registry = (
        market_registry if market_registry is not None else build_market_registry(resolved_cfg)
    )
    f_lat, f_lon, loc_meta = _resolve_farmer_coords(registry, farmer_lat, farmer_lon, origin_market)

    norm_crop = normalize_commodity_name(crop)
    work = prices_df.copy()
    if not work.empty:
        work["date"] = pd.to_datetime(work["date"], errors="coerce").dt.normalize()
        work["commodity"] = work["commodity"].map(normalize_commodity_name)
        work["market"] = work["market"].map(normalize_market_name)
        work = work[work["commodity"].str.casefold() == norm_crop.casefold()]

    if as_of_date is not None:
        ref_date = pd.Timestamp(as_of_date).normalize()
    elif not work.empty and work["date"].notna().any():
        ref_date = work["date"].max().normalize()
    else:
        ref_date = pd.Timestamp.today().normalize()

    if not work.empty:
        work = work[work["date"] <= ref_date]

    available_entries: list[MandiComparisonEntry] = []
    unavailable_entries: list[MandiComparisonEntry] = []
    limitations: list[str] = [
        "Transport estimates use straight-line Haversine distance scaled by a road detour factor; "
        "actual freight rates vary by season and road conditions.",
        "Modal prices represent historical market-day medians (Rs./Quintal), not guaranteed spot "
        "offers for your exact grade.",
    ]

    for _, mkt in registry.iterrows():
        mkt_id = str(mkt["market_id"])
        mkt_name = str(mkt["market"])
        district = str(mkt.get("district", ""))
        v_status = str(mkt.get("verification_status", "unresolved")).lower()
        lat = mkt.get("latitude")
        lon = mkt.get("longitude")

        if v_status != "verified" or not is_valid_coordinates(lat, lon):
            unavailable_entries.append(
                MandiComparisonEntry(
                    market_id=mkt_id,
                    market_name=mkt_name,
                    district=district,
                    crop=norm_crop,
                    variety=variety,
                    unit="Rs./Quintal",
                    distance_km=None,
                    road_distance_km=None,
                    current_price=None,
                    estimated_expenses=None,
                    estimated_net_value=None,
                    estimated_net_lot_value=None,
                    expense_breakdown={},
                    price_update_date=None,
                    days_since_update=None,
                    ranking=None,
                    data_reliability_status="unverified_coordinates",
                    notes="Market coordinates are unverified; excluded from distance ranking.",
                )
            )
            continue

        dist_km = haversine_km(f_lat, f_lon, float(lat), float(lon))
        if max_distance_km is not None and dist_km > max_distance_km:
            continue

        mkt_prices = (
            work[
                (work.get("market_id", pd.Series("", index=work.index)) == mkt_id)
                | (work["market"].str.casefold() == mkt_name.casefold())
            ]
            if not work.empty
            else pd.DataFrame()
        )
        latest_row, note = _select_latest_market_row(mkt_prices, variety=variety)

        if latest_row is None:
            status = "unavailable" if note != "incompatible_unit" else "incompatible_unit"
            unavailable_entries.append(
                MandiComparisonEntry(
                    market_id=mkt_id,
                    market_name=mkt_name,
                    district=district,
                    crop=norm_crop,
                    variety=variety,
                    unit="Rs./Quintal",
                    distance_km=round(dist_km, 2),
                    road_distance_km=round(dist_km * model.road_detour_factor, 2),
                    current_price=None,
                    estimated_expenses=None,
                    estimated_net_value=None,
                    estimated_net_lot_value=None,
                    expense_breakdown={},
                    price_update_date=None,
                    days_since_update=None,
                    ranking=None,
                    data_reliability_status=status,
                    notes="No valid Rs./Quintal modal price available on or before reference date.",
                )
            )
            continue

        price_val = float(latest_row["modal_price"])
        price_dt = pd.Timestamp(latest_row["date"]).normalize()
        days_old = int((ref_date - price_dt).days)
        q_flag = str(latest_row.get("data_quality_flag", "ok"))

        if days_old > stale_thresh:
            rel_status = "stale"
        elif days_old > warn_thresh:
            rel_status = "aging"
        else:
            rel_status = "fresh"

        if q_flag != "ok":
            note = f"{note} Quality flag: {q_flag}.".strip()

        expenses = model.estimate_expenses_per_quintal(
            distance_km=dist_km,
            quantity_quintals=quantity_quintals,
            modal_price_per_quintal=price_val,
        )
        total_exp = expenses["total_expenses_per_quintal"]
        net_val = round(price_val - total_exp, 2)
        net_lot = round(net_val * quantity_quintals, 2)

        available_entries.append(
            MandiComparisonEntry(
                market_id=mkt_id,
                market_name=mkt_name,
                district=district,
                crop=norm_crop,
                variety=str(latest_row.get("variety") or variety or "Unknown"),
                unit="Rs./Quintal",
                distance_km=round(dist_km, 2),
                road_distance_km=expenses["road_distance_km"],
                current_price=round(price_val, 2),
                estimated_expenses=total_exp,
                estimated_net_value=net_val,
                estimated_net_lot_value=net_lot,
                expense_breakdown=expenses,
                price_update_date=str(price_dt.date()),
                days_since_update=days_old,
                ranking=None,
                data_reliability_status=rel_status,
                notes=note or None,
            )
        )

    # Rank markets: fresh/aging markets with highest net value first; stale still ranked but flagged
    available_entries.sort(
        key=lambda e: (
            1 if e.data_reliability_status == "stale" else 0,
            -(e.estimated_net_value if e.estimated_net_value is not None else float("-inf")),
            e.distance_km if e.distance_km is not None else float("inf"),
        )
    )

    ranked_available: list[MandiComparisonEntry] = []
    for idx, entry in enumerate(available_entries, start=1):
        ranked_available.append(
            MandiComparisonEntry(**{**entry.to_dict(), "ranking": idx})
        )

    all_entries = ranked_available + unavailable_entries
    best_entry = ranked_available[0] if ranked_available else None

    return MandiComparisonResult(
        crop=norm_crop,
        variety=variety,
        as_of_date=str(ref_date.date()),
        quantity_quintals=quantity_quintals,
        vehicle_type=model.vehicle_type,
        farmer_location=loc_meta,
        best_market=best_entry.market_name if best_entry else None,
        best_net_value=best_entry.estimated_net_value if best_entry else None,
        comparisons=all_entries,
        limitations=limitations,
    )
