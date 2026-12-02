"""Module 6: Market Trend Intelligence.

Produces crop-wise price trends, cross-market spreads, seasonal patterns,
historical volatility, arrival trends (where available), observational weather
notes, and recent unusual price movement summaries without causal overclaiming.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from farmprice.clean.markets import normalize_commodity_name, normalize_market_name
from farmprice.intelligence.anomaly_detection import detect_market_anomalies


def _pct_change(latest: float | None, baseline: float | None) -> float | None:
    if latest is None or baseline is None or baseline <= 0:
        return None
    return round((latest - baseline) / baseline * 100.0, 2)


def _summarize_crop_trend(crop_df: pd.DataFrame, ref_date: pd.Timestamp) -> dict[str, Any]:
    daily = (
        crop_df.groupby("date", as_index=False)["modal_price"]
        .median()
        .sort_values("date")
        .reset_index(drop=True)
    )
    latest_date = daily["date"].max()
    latest_price = float(daily.loc[daily["date"] == latest_date, "modal_price"].iloc[-1])

    def price_near(days_ago: int) -> float | None:
        target = latest_date - pd.Timedelta(days=days_ago)
        past = daily[daily["date"] <= target]
        if past.empty:
            return None
        return float(past["modal_price"].iloc[-1])

    p7 = price_near(7)
    p30 = price_near(30)
    p90 = price_near(90)

    chg7 = _pct_change(latest_price, p7)
    chg30 = _pct_change(latest_price, p30)
    chg90 = _pct_change(latest_price, p90)

    if chg7 is not None and chg7 >= 3.0:
        direction = "upward"
    elif chg7 is not None and chg7 <= -3.0:
        direction = "downward"
    else:
        direction = "sideways"

    # Historical volatility
    recent_30 = daily[daily["date"] >= latest_date - pd.Timedelta(days=30)]["modal_price"]
    all_pct = daily["modal_price"].pct_change().dropna() * 100.0
    cv_pct = (
        float(recent_30.std() / recent_30.mean() * 100.0)
        if len(recent_30) >= 3 and recent_30.mean() > 0
        else 0.0
    )

    # Seasonal position (same calendar month across history)
    cur_month = int(latest_date.month)
    same_month = daily[daily["date"].dt.month == cur_month]["modal_price"]
    seasonal_med = float(same_month.median()) if not same_month.empty else latest_price
    vs_seasonal = _pct_change(latest_price, seasonal_med)

    monthly_profile = [
        {
            "month": int(m),
            "median_price": round(float(grp["modal_price"].median()), 2),
            "mean_price": round(float(grp["modal_price"].mean()), 2),
            "observations": int(len(grp)),
        }
        for m, grp in daily.groupby(daily["date"].dt.month)
    ]

    return {
        "latest_date": str(latest_date.date()),
        "days_since_update": int((ref_date - latest_date).days),
        "latest_median_price": round(latest_price, 2),
        "change_7d_pct": chg7,
        "change_30d_pct": chg30,
        "change_90d_pct": chg90,
        "trend_direction": direction,
        "volatility": {
            "recent_30d_cv_pct": round(cv_pct, 2),
            "daily_return_std_pct": round(float(all_pct.std()), 2) if len(all_pct) > 2 else 0.0,
        },
        "seasonality": {
            "current_month": cur_month,
            "historical_month_median": round(seasonal_med, 2),
            "vs_seasonal_median_pct": vs_seasonal,
            "monthly_profile": monthly_profile,
        },
    }


def _summarize_market_spread(crop_df: pd.DataFrame) -> dict[str, Any]:
    latest_per_mkt = (
        crop_df.sort_values("date")
        .groupby("market", as_index=False)
        .last()[["market", "district", "date", "modal_price"]]
    )
    if latest_per_mkt.empty:
        return {"markets": [], "spread_inr": 0.0, "spread_pct": 0.0}

    latest_per_mkt = latest_per_mkt.sort_values("modal_price", ascending=False)
    hi_row = latest_per_mkt.iloc[0]
    lo_row = latest_per_mkt.iloc[-1]
    spread = float(hi_row["modal_price"] - lo_row["modal_price"])
    med = float(latest_per_mkt["modal_price"].median())
    spread_pct = round(spread / med * 100.0, 2) if med > 0 else 0.0

    return {
        "highest_market": str(hi_row["market"]),
        "highest_price": round(float(hi_row["modal_price"]), 2),
        "lowest_market": str(lo_row["market"]),
        "lowest_price": round(float(lo_row["modal_price"]), 2),
        "spread_inr": round(spread, 2),
        "spread_pct": spread_pct,
        "markets": [
            {
                "market": str(r["market"]),
                "district": str(r.get("district", "")),
                "latest_date": str(pd.Timestamp(r["date"]).date()),
                "modal_price": round(float(r["modal_price"]), 2),
            }
            for _, r in latest_per_mkt.iterrows()
        ],
    }


def _summarize_arrivals(crop_df: pd.DataFrame) -> dict[str, Any]:
    if "arrivals" not in crop_df.columns:
        return {"available": False, "note": "Arrivals column not present in dataset."}
    arr = pd.to_numeric(crop_df["arrivals"], errors="coerce")
    valid = crop_df.loc[arr.notna()].copy()
    if valid.empty:
        return {
            "available": False,
            "note": "Arrivals volume is unavailable in the historical archive for this crop.",
        }
    valid["arrivals_num"] = pd.to_numeric(valid["arrivals"], errors="coerce")
    daily_arr = valid.groupby("date", as_index=False)["arrivals_num"].sum().sort_values("date")
    latest_dt = daily_arr["date"].max()
    recent_7 = daily_arr[daily_arr["date"] > latest_dt - pd.Timedelta(days=7)]["arrivals_num"].sum()
    prev_7 = daily_arr[
        (daily_arr["date"] <= latest_dt - pd.Timedelta(days=7))
        & (daily_arr["date"] > latest_dt - pd.Timedelta(days=14))
    ]["arrivals_num"].sum()
    chg_pct = _pct_change(float(recent_7), float(prev_7)) if prev_7 > 0 else None
    return {
        "available": True,
        "latest_7d_total": round(float(recent_7), 2),
        "previous_7d_total": round(float(prev_7), 2),
        "change_7d_pct": chg_pct,
        "note": "Arrival totals reflect reported mandi volumes where available.",
    }


def _summarize_weather_observations(crop_df: pd.DataFrame) -> dict[str, Any]:
    if not {"rain_mm", "temperature_max", "temperature_min"}.issubset(crop_df.columns):
        return {
            "available": False,
            "observational_note": "Weather fields unavailable; no observational summary computed.",
        }

    w = crop_df.dropna(subset=["rain_mm", "temperature_max"]).copy()
    if w.empty:
        return {
            "available": False,
            "observational_note": "No matched weather observations for selected records.",
        }

    latest_dt = w["date"].max()
    recent_7 = w[w["date"] > latest_dt - pd.Timedelta(days=7)]
    corr_rain = float(w["modal_price"].corr(w["rain_mm"])) if w["rain_mm"].std() > 0 else 0.0
    corr_tmax = (
        float(w["modal_price"].corr(w["temperature_max"]))
        if w["temperature_max"].std() > 0
        else 0.0
    )
    if np.isnan(corr_rain):
        corr_rain = 0.0
    if np.isnan(corr_tmax):
        corr_tmax = 0.0

    rain_7d_mean = float(recent_7["rain_mm"].mean()) if not recent_7.empty else 0.0
    tmax_7d_mean = float(recent_7["temperature_max"].mean()) if not recent_7.empty else 0.0

    observations: list[str] = []
    if rain_7d_mean >= 10.0:
        observations.append(
            f"Recent 7-day average rainfall is elevated ({rain_7d_mean:.1f} mm/day), "
            "which historically coincides with transport or harvest disruptions."
        )
    else:
        observations.append(
            f"Recent 7-day average rainfall is mild ({rain_7d_mean:.1f} mm/day)."
        )

    return {
        "available": True,
        "recent_7d_avg_rain_mm": round(rain_7d_mean, 2),
        "recent_7d_avg_tmax_c": round(tmax_7d_mean, 2),
        "historical_corr_rain": round(corr_rain, 3),
        "historical_corr_tmax": round(corr_tmax, 3),
        "observations": observations,
        "observational_note": (
            "Weather summaries and correlations are observational only and do not establish "
            "direct causation of price movements."
        ),
    }


def analyze_market_trends(
    master_df: pd.DataFrame,
    crop: str | None = None,
    market: str | None = None,
    as_of_date: str | pd.Timestamp | None = None,
    anomaly_lookback_days: int = 30,
) -> dict[str, Any]:
    """Generate comprehensive market trend intelligence across crops and mandis."""
    if master_df.empty:
        return {
            "as_of_date": str(pd.Timestamp.today().date()),
            "crops": {},
            "anomalies": [],
            "disclaimer": "Historical market trend summary; correlations do not imply causation.",
        }

    work = master_df.copy()
    work["date"] = pd.to_datetime(work["date"], errors="coerce").dt.normalize()
    work = work.dropna(subset=["date", "modal_price"])
    work["modal_price"] = pd.to_numeric(work["modal_price"], errors="coerce")
    work = work[work["modal_price"] > 0]
    work["commodity"] = work["commodity"].map(normalize_commodity_name)
    work["market"] = work["market"].map(normalize_market_name)

    ref_date = pd.Timestamp(as_of_date).normalize() if as_of_date else work["date"].max()
    work = work[work["date"] <= ref_date]

    if crop:
        norm_c = normalize_commodity_name(crop).casefold()
        work = work[work["commodity"].str.casefold() == norm_c]
    if market:
        norm_m = normalize_market_name(market).casefold()
        work = work[work["market"].str.casefold() == norm_m]

    if work.empty:
        return {
            "as_of_date": str(ref_date.date()),
            "crops": {},
            "anomalies": [],
            "disclaimer": "No valid observations matched the requested crop/market filter.",
        }

    crops_out: dict[str, Any] = {}
    for crop_name, c_grp in work.groupby("commodity", sort=True):
        # Cross-market spread uses all markets for that crop even if filtered, if available
        crops_out[str(crop_name)] = {
            "trend": _summarize_crop_trend(c_grp, ref_date=ref_date),
            "market_differences": _summarize_market_spread(c_grp),
            "arrivals_trend": _summarize_arrivals(c_grp),
            "weather_observations": _summarize_weather_observations(c_grp),
        }

    anomalies = detect_market_anomalies(
        work,
        crop=crop,
        market=market,
        lookback_days=anomaly_lookback_days,
        as_of_date=ref_date,
    )

    return {
        "as_of_date": str(ref_date.date()),
        "crops": crops_out,
        "recent_anomalies": [a.to_dict() for a in anomalies[:20]],
        "disclaimer": (
            "Market trends summarize historical mandi prices and observational weather patterns; "
            "statistical associations do not prove causal drivers."
        ),
    }
